"""Pydantic schemas used by the API layer (request/response contracts)."""
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class AnalyzeRequest(BaseModel):
    file_path: Optional[str] = Field(
        default=None, description="Absolute path inside LOG_WATCH_DIR/UPLOADS_DIR to analyze"
    )
    raw_content: Optional[str] = Field(
        default=None, description="Inline content to analyze instead of a file path"
    )
    task_type: str = Field(default="log_analysis", description="log_analysis | report | custom")
    instructions: Optional[str] = Field(
        default=None, description="Extra natural-language instructions for the LLM"
    )
    notify_emails: List[EmailStr] = Field(default_factory=list)
    trigger_n8n_workflow: Optional[str] = Field(
        default=None, description="Name of an n8n webhook workflow to trigger with the result"
    )


class AnalyzeResponse(BaseModel):
    task_run_id: str
    status: str
    severity: Optional[str] = None
    summary: Optional[str] = None
    report_path: Optional[str] = None
    email_sent: bool = False
    workflow_triggered: bool = False
    error: Optional[str] = None


class ReportGenerateRequest(BaseModel):
    title: str
    content: str = Field(description="Body content for the report (markdown supported)")
    format: str = Field(default="markdown", description="markdown | json | csv | pdf")
    data: Optional[Any] = Field(default=None, description="Structured data for json/csv formats")


class ReportResponse(BaseModel):
    report_id: str
    title: str
    format: str
    file_path: str


class EmailSendRequest(BaseModel):
    to: List[EmailStr]
    subject: str
    body: str
    is_html: bool = False
    attachment_paths: List[str] = Field(default_factory=list)


class EmailSendResponse(BaseModel):
    success: bool
    error: Optional[str] = None


class WorkflowTriggerRequest(BaseModel):
    payload: dict = Field(default_factory=dict)


class WorkflowTriggerResponse(BaseModel):
    triggered: bool
    n8n_status_code: Optional[int] = None
    n8n_response: Optional[Any] = None
    error: Optional[str] = None


class TaskRunOut(BaseModel):
    id: str
    task_type: str
    status: str
    input_summary: Optional[str]
    result: Optional[dict]
    error: Optional[str]

    model_config = ConfigDict(from_attributes=True)
