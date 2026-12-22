
import os
import logging

from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from apscheduler.schedulers.background import BackgroundScheduler

# LOAD ENVIRONMENT CONFIGURATION
PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(PROJECT_ROOT / ".env")

logger = logging.getLogger(__name__)

# SCHEDULER CONFIGURATION
CHECK_INTERVAL_MINUTES = int(
    os.getenv("REMINDER_CHECK_INTERVAL_MINUTES", "5")
)

if CHECK_INTERVAL_MINUTES <= 0:
    raise ValueError(
        "REMINDER_CHECK_INTERVAL_MINUTES must be greater than zero."
    )

# REMINDER SCHEDULER
scheduler = BackgroundScheduler(
    timezone=ZoneInfo("Africa/Johannesburg"),
    job_defaults={
        "coalesce": True,
        "max_instances": 1,
        "misfire_grace_time": 60
    }
)


# START REMINDER SCHEDULER
def start_reminder_scheduler():

    if scheduler.running:
        logger.info(
            "Reminder scheduler is already running."
        )
        return

    from app.services.reminder_service import run_reminder_check

    scheduler.add_job(
        run_reminder_check,
        trigger="interval",
        minutes=CHECK_INTERVAL_MINUTES,
        id="pending_approval_reminders",
        replace_existing=True,
        max_instances=1,
        coalesce=True
    )

    scheduler.start()

    logger.info(
        "Reminder scheduler started. "
        "Check interval: %s minutes.",
        CHECK_INTERVAL_MINUTES
    )


# STOP REMINDER SCHEDULER
def stop_reminder_scheduler():

    if scheduler.running:
        scheduler.shutdown(wait=False)

        logger.info(
            "Reminder scheduler stopped."
        )
