
import os
import smtplib
import logging

from datetime import timedelta
from email.message import EmailMessage
from urllib.parse import urlencode

from dotenv import load_dotenv

from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal

from app.models import (
    Asset,
    ApprovalHistory,
    ReminderLog,
    User,
    Role
)

load_dotenv()

logger = logging.getLogger(__name__)

REMINDER_THRESHOLD_MINUTES = int(
    os.getenv("REMINDER_THRESHOLD_MINUTES", "120")
)


# EMAIL CONFIGURATION
def send_reminder_email(
    recipient_email: str,
    asset: Asset
):
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = os.getenv("SMTP_USERNAME")
    smtp_password = os.getenv("SMTP_PASSWORD")
    sender_email = os.getenv("SMTP_FROM_EMAIL")

    if not all([smtp_host, sender_email]):
        raise ValueError(
            "SMTP_HOST and SMTP_FROM_EMAIL must be configured."
        )

    base_url = os.getenv(
        "APP_BASE_URL",
        "http://127.0.0.1:8000"
    ).rstrip("/")

    # PRESERVE THE APPROVAL DESTINATION THROUGH LOGIN
    return_url = "/dashboard/pending-approvals"

    login_query = urlencode({
        "return_url": return_url
    })

    approval_url = (
        f"{base_url}/auth/login?{login_query}"
    )

    message = EmailMessage()

    message["Subject"] = (
        f"Pending Asset Approval Reminder - {asset.asset_tag}"
    )

    message["From"] = sender_email
    message["To"] = recipient_email

    message.set_content(
        f"""
Hello,

This is a reminder that an asset is still awaiting approval.

Asset Details:

Asset Tag: {asset.asset_tag}
Make: {asset.make}
Model: {asset.model}

The asset has been awaiting approval for at least
{REMINDER_THRESHOLD_MINUTES} minutes.

Please review this submission.

Review Pending Approvals:
{approval_url}

Regards,
IT Asset Register System
"""
    )

    with smtplib.SMTP(
        smtp_host,
        smtp_port,
        timeout=30
    ) as server:

        server.starttls()

        if smtp_username and smtp_password:
            server.login(
                smtp_username,
                smtp_password
            )

        server.send_message(message)


# PROCESS PENDING APPROVAL REMINDERS
def process_pending_approval_reminders(
    db: Session
):
    threshold = REMINDER_THRESHOLD_MINUTES

    if threshold <= 0:
        raise ValueError(
            "REMINDER_THRESHOLD_MINUTES must be greater than zero."
        )

    # GET CURRENT DATABASE TIME
    database_now = db.scalar(
        select(func.now())
    )

    if database_now is None:
        raise RuntimeError(
            "Could not retrieve the database server time."
        )

    # FIND LATEST SUBMISSION FOR EACH ASSET
    latest_submission_query = (
        select(
            ApprovalHistory.approval_history_id.label(
                "submission_history_id"
            ),
            ApprovalHistory.asset_id.label("asset_id"),
            func.row_number().over(
                partition_by=ApprovalHistory.asset_id,
                order_by=(
                    ApprovalHistory.created_at.desc(),
                    ApprovalHistory.approval_history_id.desc()
                )
            ).label("row_number")
        )
        .where(
            ApprovalHistory.action.in_(
                ["submitted", "resubmitted"]
            )
        )
        .subquery()
    )

    # CALCULATE DATABASE-BASED REMINDER CUTOFF
    cutoff_time = (
        func.now()
        - text(f"INTERVAL '{threshold} minutes'")
    )

    # FIND OVERDUE PENDING APPROVALS
    overdue_assets = db.execute(
        select(
            Asset,
            ApprovalHistory
        )
        .join(
            latest_submission_query,
            (
                latest_submission_query.c.asset_id
                == Asset.asset_id
            )
            & (
                latest_submission_query.c.row_number == 1
            )
        )
        .join(
            ApprovalHistory,
            ApprovalHistory.approval_history_id
            == latest_submission_query.c.submission_history_id
        )
        .where(
            Asset.approval_status == "pending_approval",
            ApprovalHistory.created_at <= cutoff_time
        )
    ).all()

    if not overdue_assets:
        logger.info(
            "No overdue pending approval submissions found."
        )
        return 0

    # FIND AN ACTIVE APPROVER
    approver = db.execute(
        select(User)
        .join(
            Role,
            User.role_id == Role.role_id
        )
        .where(
            Role.role_name == "Approver",
            User.is_active.is_(True)
        )
        .order_by(User.user_id)
    ).scalars().first()

    if not approver:
        logger.warning(
            "No active approver found. Reminders were not sent."
        )
        return 0

    if not approver.email:
        logger.warning(
            "The configured approver has no email address."
        )
        return 0

    reminders_sent = 0
    threshold_seconds = threshold * 60

    # PROCESS EACH OVERDUE SUBMISSION
    for asset, submission in overdue_assets:

        elapsed_seconds = (
            database_now - submission.created_at
        ).total_seconds()

        period_number = int(
            elapsed_seconds // threshold_seconds
        )

        period_start = (
            submission.created_at
            + timedelta(
                seconds=period_number * threshold_seconds
            )
        )

        # CHECK FOR AN EXISTING REMINDER
        existing_reminder = db.execute(
            select(ReminderLog.reminder_log_id)
            .where(
                ReminderLog.asset_id == asset.asset_id,
                ReminderLog.submission_history_id
                == submission.approval_history_id,
                ReminderLog.period_start == period_start
            )
        ).scalar_one_or_none()

        if existing_reminder:
            continue

        try:
            # SEND REMINDER EMAIL
            send_reminder_email(
                approver.email,
                asset
            )

            # SAVE REMINDER RECORD
            reminder = ReminderLog(
                asset_id=asset.asset_id,
                submission_history_id=(
                    submission.approval_history_id
                ),
                recipient_email=approver.email,
                period_start=period_start
            )

            db.add(reminder)
            db.commit()

            reminders_sent += 1

            logger.info(
                "Reminder sent for asset %s to %s",
                asset.asset_tag,
                approver.email
            )

        except IntegrityError:
            db.rollback()

            logger.warning(
                "Duplicate reminder prevented for asset %s",
                asset.asset_tag
            )

        except Exception:
            db.rollback()

            logger.exception(
                "Failed to send reminder for asset %s",
                asset.asset_tag
            )

    return reminders_sent


# SCHEDULED REMINDER CHECK
def run_reminder_check():

    db = SessionLocal()

    try:
        count = process_pending_approval_reminders(db)

        logger.info(
            "Reminder check completed. Reminders sent: %s",
            count
        )

    except Exception:
        db.rollback()

        logger.exception(
            "Reminder checker failed."
        )

    finally:
        db.close()
