"""
Email service — sends automated emails (with optional attachments) over SMTP.

This replaces the manual "operations team sends a status email" step with
an automated call from either the API directly, the LangGraph decision
engine, or an n8n workflow node (HTTP Request -> this service's endpoint).
"""
import logging
import mimetypes
import smtplib
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class EmailServiceError(RuntimeError):
    pass


def send_email(
    to: list[str],
    subject: str,
    body: str,
    is_html: bool = False,
    attachment_paths: list[str] | None = None,
) -> None:
    """Send an email via the configured SMTP server. Raises EmailServiceError on failure."""
    if not to:
        raise EmailServiceError("At least one recipient is required")

    msg = MIMEMultipart()
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_ADDRESS}>"
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "html" if is_html else "plain"))

    for path_str in attachment_paths or []:
        path = Path(path_str)
        if not path.is_file():
            logger.warning("Attachment not found, skipping: %s", path)
            continue
        ctype, _ = mimetypes.guess_type(path.name)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        with open(path, "rb") as f:
            part = MIMEApplication(f.read(), _subtype=subtype)
        part.add_header("Content-Disposition", "attachment", filename=path.name)
        msg.attach(part)

    try:
        if settings.SMTP_USE_TLS:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=30)
            server.starttls()
        else:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=30)

        if settings.SMTP_USERNAME:
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)

        server.sendmail(settings.SMTP_FROM_ADDRESS, to, msg.as_string())
        server.quit()
    except (smtplib.SMTPException, OSError) as exc:
        logger.error("Failed to send email: %s", exc)
        raise EmailServiceError(str(exc)) from exc
