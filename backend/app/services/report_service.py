"""
Report generation service.

Writes structured operational reports to REPORTS_DIR in the requested
format. Reports are what gets emailed to team leads / dev managers, and
what n8n workflows attach to notification messages.
"""
import csv
import datetime as dt
import json
import logging
import re
from pathlib import Path
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class ReportServiceError(RuntimeError):
    pass


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9-_]+", "-", title.strip().lower())
    return re.sub(r"-{2,}", "-", slug).strip("-") or "report"


def _timestamped_filename(title: str, extension: str) -> Path:
    ts = dt.datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    filename = f"{_slugify(title)}-{ts}.{extension}"
    return Path(settings.REPORTS_DIR) / filename


def generate_markdown_report(title: str, content: str) -> Path:
    path = _timestamped_filename(title, "md")
    body = f"# {title}\n\n_Generated: {dt.datetime.utcnow().isoformat()}Z_\n\n{content}\n"
    path.write_text(body, encoding="utf-8")
    return path


def generate_json_report(title: str, content: str, data: Any | None = None) -> Path:
    path = _timestamped_filename(title, "json")
    payload = {
        "title": title,
        "generated_at": dt.datetime.utcnow().isoformat() + "Z",
        "summary": content,
        "data": data,
    }
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return path


def generate_csv_report(title: str, data: list[dict]) -> Path:
    if not data:
        raise ReportServiceError("CSV report requires a non-empty list of row dicts")
    path = _timestamped_filename(title, "csv")
    fieldnames = list(data[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)
    return path


def generate_pdf_report(title: str, content: str) -> Path:
    """Lightweight PDF export using fpdf2 (no external system deps required)."""
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    path = _timestamped_filename(title, "pdf")
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 10, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 11)
    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 9)
    pdf.multi_cell(
        0, 6, f"Generated: {dt.datetime.utcnow().isoformat()}Z", new_x=XPos.LMARGIN, new_y=YPos.NEXT
    )
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 11)
    for line in content.splitlines() or [""]:
        pdf.multi_cell(0, 6, line, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.output(str(path))
    return path


def generate_report(title: str, content: str, fmt: str = "markdown", data: Any | None = None) -> Path:
    fmt = fmt.lower()
    if fmt == "markdown":
        return generate_markdown_report(title, content)
    if fmt == "json":
        return generate_json_report(title, content, data)
    if fmt == "csv":
        if not isinstance(data, list):
            raise ReportServiceError("CSV format requires `data` to be a list of row dicts")
        return generate_csv_report(title, data)
    if fmt == "pdf":
        return generate_pdf_report(title, content)
    raise ReportServiceError(f"Unsupported report format: {fmt}")
