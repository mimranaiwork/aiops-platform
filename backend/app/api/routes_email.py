from fastapi import APIRouter, Depends

from app.api.deps import verify_api_key
from app.models.schemas import EmailSendRequest, EmailSendResponse
from app.services import db_service
from app.services.email_service import EmailServiceError, send_email

router = APIRouter(tags=["email"], dependencies=[Depends(verify_api_key)])


@router.post("/email/send", response_model=EmailSendResponse)
def send_email_route(request: EmailSendRequest):
    recipients = [str(r) for r in request.to]
    try:
        send_email(
            to=recipients,
            subject=request.subject,
            body=request.body,
            is_html=request.is_html,
            attachment_paths=request.attachment_paths,
        )
        db_service.save_email_log(recipients, request.subject, request.attachment_paths, success=True)
        return EmailSendResponse(success=True)
    except EmailServiceError as exc:
        db_service.save_email_log(
            recipients, request.subject, request.attachment_paths, success=False, error=str(exc)
        )
        return EmailSendResponse(success=False, error=str(exc))
