"""
ORM models.

TaskRun        - one row per decision-engine (LangGraph) execution
LogAnalysis    - structured result of analyzing a log/file
Report         - generated report metadata (path on disk + summary)
EmailLog       - record of every email the platform has sent
"""
import datetime as dt
import uuid

from sqlalchemy import JSON, Boolean, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> dt.datetime:
    return dt.datetime.utcnow()


class TaskRun(Base):
    __tablename__ = "task_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_type: Mapped[str] = mapped_column(String(64))  # e.g. "log_analysis", "report", "email"
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending|running|completed|failed
    input_summary: Mapped[str] = mapped_column(Text, nullable=True)
    result: Mapped[dict] = mapped_column(JSON, nullable=True)
    error: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    completed_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=True)


class LogAnalysis(Base):
    __tablename__ = "log_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_run_id: Mapped[str] = mapped_column(String(36), nullable=True)
    source_path: Mapped[str] = mapped_column(String(512))
    severity: Mapped[str] = mapped_column(String(32), default="info")  # info|warning|critical
    summary: Mapped[str] = mapped_column(Text)
    raw_excerpt: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(256))
    format: Mapped[str] = mapped_column(String(16))  # markdown|json|csv|pdf
    file_path: Mapped[str] = mapped_column(String(512))
    summary: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


class EmailLog(Base):
    __tablename__ = "email_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recipients: Mapped[str] = mapped_column(Text)  # comma-separated
    subject: Mapped[str] = mapped_column(String(512))
    attachments: Mapped[str] = mapped_column(Text, nullable=True)  # comma-separated paths
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    error: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
