from fastapi import APIRouter, Depends

from app.api.deps import verify_api_key
from app.models.schemas import ReportGenerateRequest, ReportResponse
from app.services import db_service, report_service

router = APIRouter(tags=["reports"], dependencies=[Depends(verify_api_key)])


@router.post("/reports/generate", response_model=ReportResponse)
def generate_report(request: ReportGenerateRequest):
    path = report_service.generate_report(
        title=request.title, content=request.content, fmt=request.format, data=request.data
    )
    report_id = db_service.save_report(
        title=request.title, fmt=request.format, file_path=str(path), summary=request.content[:500]
    )
    return ReportResponse(report_id=report_id, title=request.title, format=request.format, file_path=str(path))
