"""
/analyze — the primary entrypoint into the decision engine.

A caller (operations team UI, n8n cron workflow, script) submits a file path
or raw content. The LangGraph engine ingests it, analyzes it with the local
LLM (Ollama), decides what to do (write a report / send an email / trigger an
n8n workflow), and executes that decision — all in one call.
"""
import logging

from fastapi import APIRouter, Depends

from app.api.deps import verify_api_key
from app.graph.decision_engine import run_decision_engine
from app.models.schemas import AnalyzeRequest, AnalyzeResponse
from app.services import db_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["analyze"], dependencies=[Depends(verify_api_key)])


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    input_summary = request.file_path or (request.raw_content or "")[:200]
    task_run_id = db_service.create_task_run(task_type=request.task_type, input_summary=input_summary)

    initial_state = {
        "task_type": request.task_type,
        "file_path": request.file_path,
        "raw_content": request.raw_content,
        "instructions": request.instructions,
        "notify_emails": [str(e) for e in request.notify_emails],
        "trigger_n8n_workflow": request.trigger_n8n_workflow,
        "task_run_id": task_run_id,
        "email_sent": False,
        "workflow_triggered": False,
    }

    try:
        final_state = run_decision_engine(initial_state)
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Decision engine run failed")
        db_service.complete_task_run(task_run_id, error=str(exc))
        return AnalyzeResponse(task_run_id=task_run_id, status="failed", error=str(exc))

    error = final_state.get("error")
    db_service.complete_task_run(
        task_run_id,
        result={
            "severity": final_state.get("severity"),
            "analysis": final_state.get("analysis"),
            "report_path": final_state.get("report_path"),
            "email_sent": final_state.get("email_sent", False),
            "workflow_triggered": final_state.get("workflow_triggered", False),
        },
        error=error,
    )

    return AnalyzeResponse(
        task_run_id=task_run_id,
        status="failed" if error else "completed",
        severity=final_state.get("severity"),
        summary=final_state.get("analysis"),
        report_path=final_state.get("report_path"),
        email_sent=final_state.get("email_sent", False),
        workflow_triggered=final_state.get("workflow_triggered", False),
        error=error,
    )
