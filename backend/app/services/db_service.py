"""Persistence helpers wrapping the raw ORM models for common operations."""
from typing import Optional

from app.db.base import get_session
from app.db.models import EmailLog, LogAnalysis, Report, TaskRun


def create_task_run(task_type: str, input_summary: str | None = None) -> str:
    with get_session() as session:
        run = TaskRun(task_type=task_type, status="running", input_summary=input_summary)
        session.add(run)
        session.flush()
        return run.id


def complete_task_run(task_run_id: str, result: dict | None = None, error: str | None = None) -> None:
    import datetime as dt

    with get_session() as session:
        run = session.get(TaskRun, task_run_id)
        if run is None:
            return
        run.status = "failed" if error else "completed"
        run.result = result
        run.error = error
        run.completed_at = dt.datetime.utcnow()


def get_task_run(task_run_id: str) -> Optional[TaskRun]:
    with get_session() as session:
        return session.get(TaskRun, task_run_id)


def list_task_runs(limit: int = 50) -> list[TaskRun]:
    with get_session() as session:
        return (
            session.query(TaskRun)
            .order_by(TaskRun.created_at.desc())
            .limit(limit)
            .all()
        )


def save_log_analysis(
    task_run_id: str, source_path: str, severity: str, summary: str, raw_excerpt: str | None = None
) -> str:
    with get_session() as session:
        analysis = LogAnalysis(
            task_run_id=task_run_id,
            source_path=source_path,
            severity=severity,
            summary=summary,
            raw_excerpt=raw_excerpt,
        )
        session.add(analysis)
        session.flush()
        return analysis.id


def save_report(title: str, fmt: str, file_path: str, summary: str | None = None) -> str:
    with get_session() as session:
        report = Report(title=title, format=fmt, file_path=file_path, summary=summary)
        session.add(report)
        session.flush()
        return report.id


def save_email_log(
    recipients: list[str], subject: str, attachments: list[str], success: bool, error: str | None = None
) -> str:
    with get_session() as session:
        log = EmailLog(
            recipients=",".join(recipients),
            subject=subject,
            attachments=",".join(attachments),
            success=success,
            error=error,
        )
        session.add(log)
        session.flush()
        return log.id
