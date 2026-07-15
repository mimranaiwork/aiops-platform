"""
Scheduler for repetitive operational workflows.

Example: scan LOG_WATCH_DIR every morning, analyze any new/changed logs
with the LangGraph engine, and email a digest to the ops team. This is the
"automating repetitive operational workflows" requirement — no human has
to remember to kick this off.

For more complex scheduling/branching logic, prefer modeling the workflow
in n8n instead (cron trigger node -> HTTP Request to /api/v1/analyze).
This in-process scheduler is best for simple, always-on housekeeping jobs.
"""
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import get_settings
from app.graph.decision_engine import run_decision_engine
from app.services import db_service, file_service

logger = logging.getLogger(__name__)
settings = get_settings()

_scheduler: BackgroundScheduler | None = None


def daily_log_scan_job() -> None:
    logger.info("Running scheduled daily log scan over %s", settings.LOG_WATCH_DIR)
    try:
        files = file_service.list_directory(pattern="*.log")
    except file_service.FileServiceError as exc:
        logger.error("Daily log scan could not list directory: %s", exc)
        return

    for path in files:
        task_run_id = db_service.create_task_run(task_type="log_analysis", input_summary=path)
        state = {
            "task_type": "log_analysis",
            "file_path": path,
            "notify_emails": [],
            "task_run_id": task_run_id,
            "email_sent": False,
            "workflow_triggered": False,
        }
        try:
            final_state = run_decision_engine(state)
            db_service.complete_task_run(
                task_run_id,
                result={
                    "severity": final_state.get("severity"),
                    "analysis": final_state.get("analysis"),
                },
                error=final_state.get("error"),
            )
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Scheduled analysis failed for %s", path)
            db_service.complete_task_run(task_run_id, error=str(exc))


def start_scheduler() -> BackgroundScheduler | None:
    global _scheduler
    if not settings.ENABLE_SCHEDULER:
        logger.info("Scheduler disabled via ENABLE_SCHEDULER=false")
        return None

    _scheduler = BackgroundScheduler(timezone="UTC")
    trigger = CronTrigger.from_crontab(settings.DAILY_LOG_SCAN_CRON)
    _scheduler.add_job(daily_log_scan_job, trigger=trigger, id="daily_log_scan", replace_existing=True)
    _scheduler.start()
    logger.info("Scheduler started with daily log scan cron='%s'", settings.DAILY_LOG_SCAN_CRON)
    return _scheduler


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
