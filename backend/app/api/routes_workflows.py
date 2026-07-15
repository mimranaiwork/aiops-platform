from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import verify_api_key
from app.models.schemas import TaskRunOut, WorkflowTriggerRequest, WorkflowTriggerResponse
from app.services import db_service
from app.services.n8n_client import get_n8n_client

router = APIRouter(tags=["workflows"], dependencies=[Depends(verify_api_key)])


@router.post("/workflows/trigger/{workflow_name}", response_model=WorkflowTriggerResponse)
def trigger_workflow(workflow_name: str, request: WorkflowTriggerRequest):
    client = get_n8n_client()
    try:
        status_code, body = client.trigger_webhook(workflow_name, request.payload)
        return WorkflowTriggerResponse(
            triggered=status_code < 400, n8n_status_code=status_code, n8n_response=body
        )
    except Exception as exc:
        return WorkflowTriggerResponse(triggered=False, error=str(exc))


@router.get("/tasks", response_model=list[TaskRunOut])
def list_tasks(limit: int = 50):
    return db_service.list_task_runs(limit=limit)


@router.get("/tasks/{task_run_id}", response_model=TaskRunOut)
def get_task(task_run_id: str):
    run = db_service.get_task_run(task_run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Task run not found")
    return run
