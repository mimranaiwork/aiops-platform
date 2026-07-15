"""Typed state passed between LangGraph nodes."""
from typing import Any, Optional, TypedDict


class AgentState(TypedDict, total=False):
    # --- inputs ---
    task_type: str  # log_analysis | report | custom
    file_path: Optional[str]
    raw_content: Optional[str]
    instructions: Optional[str]
    notify_emails: list[str]
    trigger_n8n_workflow: Optional[str]
    task_run_id: str

    # --- working data ---
    content: Optional[str]          # text actually fed to the LLM
    analysis: Optional[str]         # raw LLM output
    severity: Optional[str]         # info | warning | critical
    decision: Optional[str]         # routing decision made by `decide` node

    # --- outputs ---
    report_path: Optional[str]
    email_sent: bool
    workflow_triggered: bool
    n8n_response: Optional[Any]
    error: Optional[str]
