
from datetime import timedelta

from sqlalchemy import select, func

from app.models import (
    ApprovalHistory,
    ReminderLog
)

from app.services import reminder_service


# CREATE APPROVAL SUBMISSION
def create_submission(
    db_session,
    asset,
    user,
    action="submitted",
    created_at=None
):
    submission = ApprovalHistory(
        asset_id=asset.asset_id,
        performed_by_user_id=user.user_id,
        action=action,
        comments=None,
        created_at=created_at
    )

    db_session.add(submission)
    db_session.flush()

    return submission


# OVERDUE SUBMISSION RECEIVES REMINDER
def test_overdue_submission_receives_reminder(
    db_session,
    asset_factory,
    test_users,
    monkeypatch
):
    sent_emails = []

    def fake_send_email(recipient_email, asset):
        sent_emails.append({
            "recipient": recipient_email,
            "asset_tag": asset.asset_tag
        })

    monkeypatch.setattr(
        reminder_service,
        "send_reminder_email",
        fake_send_email
    )

    asset = asset_factory(
        asset_tag="REMINDER-OVERDUE-001"
    )

    database_now = db_session.scalar(
        select(func.now())
    )

    submission = create_submission(
        db_session,
        asset,
        test_users["capturer"],
        created_at=database_now - timedelta(
            minutes=reminder_service.REMINDER_THRESHOLD_MINUTES + 10
        )
    )

    result = reminder_service.process_pending_approval_reminders(
        db_session
    )

    assert result == 1

    assert len(sent_emails) == 1

    assert sent_emails[0]["recipient"] == (
        test_users["approver"].email
    )

    assert sent_emails[0]["asset_tag"] == asset.asset_tag

    reminder = db_session.query(ReminderLog).filter_by(
        asset_id=asset.asset_id,
        submission_history_id=submission.approval_history_id
    ).first()

    assert reminder is not None


# RECENT SUBMISSION DOES NOT RECEIVE REMINDER
def test_recent_submission_does_not_receive_reminder(
    db_session,
    asset_factory,
    test_users,
    monkeypatch
):
    sent_emails = []

    def fake_send_email(recipient_email, asset):
        sent_emails.append(recipient_email)

    monkeypatch.setattr(
        reminder_service,
        "send_reminder_email",
        fake_send_email
    )

    asset = asset_factory(
        asset_tag="REMINDER-RECENT-001"
    )

    database_now = db_session.scalar(
        select(func.now())
    )

    create_submission(
        db_session,
        asset,
        test_users["capturer"],
        created_at=database_now - timedelta(minutes=1)
    )

    result = reminder_service.process_pending_approval_reminders(
        db_session
    )

    assert result == 0

    assert len(sent_emails) == 0

    reminder_count = db_session.query(ReminderLog).filter_by(
        asset_id=asset.asset_id
    ).count()

    assert reminder_count == 0


# PREVENT DUPLICATE REMINDERS
def test_duplicate_reminder_is_prevented(
    db_session,
    asset_factory,
    test_users,
    monkeypatch
):
    sent_emails = []

    def fake_send_email(recipient_email, asset):
        sent_emails.append(recipient_email)

    monkeypatch.setattr(
        reminder_service,
        "send_reminder_email",
        fake_send_email
    )

    asset = asset_factory(
        asset_tag="REMINDER-DUPLICATE-001"
    )

    database_now = db_session.scalar(
        select(func.now())
    )

    submission = create_submission(
        db_session,
        asset,
        test_users["capturer"],
        created_at=database_now - timedelta(
            minutes=reminder_service.REMINDER_THRESHOLD_MINUTES + 10
        )
    )

    first_result = reminder_service.process_pending_approval_reminders(
        db_session
    )

    second_result = reminder_service.process_pending_approval_reminders(
        db_session
    )

    assert first_result == 1

    assert second_result == 0

    assert len(sent_emails) == 1

    reminder_count = db_session.query(ReminderLog).filter_by(
        asset_id=asset.asset_id,
        submission_history_id=submission.approval_history_id
    ).count()

    assert reminder_count == 1


# RESUBMISSION STARTS A NEW REMINDER CYCLE
def test_resubmission_starts_new_reminder_cycle(
    db_session,
    asset_factory,
    test_users,
    monkeypatch
):
    sent_emails = []

    def fake_send_email(recipient_email, asset):
        sent_emails.append(asset.asset_tag)

    monkeypatch.setattr(
        reminder_service,
        "send_reminder_email",
        fake_send_email
    )

    asset = asset_factory(
        asset_tag="REMINDER-RESUBMIT-001"
    )

    database_now = db_session.scalar(
        select(func.now())
    )

    original_submission = create_submission(
        db_session,
        asset,
        test_users["capturer"],
        action="submitted",
        created_at=database_now - timedelta(
            minutes=reminder_service.REMINDER_THRESHOLD_MINUTES + 30
        )
    )

    # First reminder for the original submission.
    first_result = reminder_service.process_pending_approval_reminders(
        db_session
    )

    assert first_result == 1

    assert len(sent_emails) == 1

    # Simulate rejection followed by a new submission.
    asset.approval_status = "pending_approval"

    database_now = db_session.scalar(
        select(func.now())
    )

    resubmission = create_submission(
        db_session,
        asset,
        test_users["capturer"],
        action="resubmitted",
        created_at=database_now - timedelta(minutes=1)
    )

    db_session.flush()

    # The recent resubmission must not inherit the old reminder cycle.
    second_result = reminder_service.process_pending_approval_reminders(
        db_session
    )

    assert second_result == 0

    assert len(sent_emails) == 1

    # Move the new submission beyond the reminder threshold.
    database_now = db_session.scalar(
        select(func.now())
    )

    resubmission.created_at = (
        database_now
        - timedelta(
            minutes=reminder_service.REMINDER_THRESHOLD_MINUTES + 5
        )
    )

    db_session.flush()

    # The new submission should now receive its own reminder.
    third_result = reminder_service.process_pending_approval_reminders(
        db_session
    )

    assert third_result == 1

    assert len(sent_emails) == 2

    original_reminder_count = db_session.query(ReminderLog).filter_by(
        asset_id=asset.asset_id,
        submission_history_id=original_submission.approval_history_id
    ).count()

    resubmission_reminder_count = db_session.query(ReminderLog).filter_by(
        asset_id=asset.asset_id,
        submission_history_id=resubmission.approval_history_id
    ).count()

    assert original_reminder_count == 1

    assert resubmission_reminder_count == 1
