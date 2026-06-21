"""APScheduler setup for live alerts and the end-of-day report."""

from __future__ import annotations

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from config.logging_config import get_logger
from config.settings import settings
from reports.daily_report import generate_daily_report
from services.alert_service import scan_all_for_live_alerts

logger = get_logger("services.scheduler")

_scheduler: BackgroundScheduler | None = None


def _live_alert_job() -> None:
    logger.debug("Scheduled live-alert sweep starting.")
    fired = scan_all_for_live_alerts()
    if fired:
        logger.info("Live-alert sweep dispatched %d alert(s).", len(fired))


def _daily_report_job() -> None:
    logger.info("Scheduled daily report starting.")
    generate_daily_report()


def build_scheduler() -> BackgroundScheduler:
    """Create and configure (but do not start) the scheduler."""
    scheduler = BackgroundScheduler(timezone=settings.scheduler_timezone)

    # Live alerts: every N minutes, Mon-Fri. The job self-gates on each
    # market's local open hours, so it is safe to run across the day.
    scheduler.add_job(
        _live_alert_job,
        CronTrigger(day_of_week="mon-fri", minute=f"*/{settings.scan_interval_minutes}"),
        id="live_alerts",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )

    # Daily report: fired before the Indian market close (15:30 IST).
    # Adjust SCHEDULER_TIMEZONE / this trigger for a different anchor market.
    scheduler.add_job(
        _daily_report_job,
        CronTrigger(day_of_week="mon-fri", hour=15, minute=15),
        id="daily_report",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    return scheduler


def start_scheduler() -> BackgroundScheduler:
    """Build, start and cache the global scheduler instance."""
    global _scheduler
    if _scheduler and _scheduler.running:
        return _scheduler
    _scheduler = build_scheduler()
    _scheduler.start()
    logger.info(
        "Scheduler started (tz=%s, interval=%dm).",
        settings.scheduler_timezone, settings.scan_interval_minutes,
    )
    return _scheduler


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")
    _scheduler = None
