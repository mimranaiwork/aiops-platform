"""
LangGraph decision engine.

This is the brain of the platform. It chains together:

    ingest  -> analyze (local LLM via Ollama) -> decide
                                                    |-- generate_report -> send_email -> END
                                                    |-- send_email -> END
                                                    |-- trigger_workflow (n8n) -> END
                                                    |-- end

Each node is a small, testable function that takes the AgentState and
returns a partial state update — this is the standard LangGraph pattern.
"""
import logging

from langgraph.graph import END, StateGraph

from app.graph.state import AgentState
from app.services import db_service, file_service, report_service
from app.services.email_service import EmailServiceError, send_email
from app.services.n8n_client import get_n8n_client
from app.services.ollama_client import OllamaError, get_ollama_client

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are an AI Ops assistant for an on-prem software operations team. "
    "Analyze the provided content (log file, report, or operational data) and respond with: "
    "1) a one-line severity rating (INFO, WARNING, or CRITICAL), "
    "2) a concise plain-English summary of what happened, "
    "3) any recommended next action. "
    "Format your response as:\nSEVERITY: <level>\nSUMMARY: <text>\nACTION: <text>"
)


def _parse_llm_output(raw: str) -> tuple[str, str]:
    """Best-effort parse of the structured LLM response into (severity, summary)."""
    severity = "info"
    summary_lines: list[str] = []
    for line in raw.splitlines():
        upper = line.strip().upper()
        if upper.startswith("SEVERITY:"):
            value = line.split(":", 1)[1].strip().lower()
            if value in {"info", "warning", "critical"}:
                severity = value
        else:
            summary_lines.append(line)
    summary = "\n".join(summary_lines).strip() or raw.strip()
    return severity, summary


# --- Nodes -------------------------------------------------------------


def ingest_node(state: AgentState) -> dict:
    if state.get("raw_content"):
        return {"content": state["raw_content"]}

    file_path = state.get("file_path")
    if not file_path:
        return {"error": "No file_path or raw_content provided to analyze"}

    try:
        content = file_service.tail_file(file_path, lines=500)
        if not content:
            content = file_service.read_file(file_path)
        return {"content": content}
    except file_service.FileServiceError as exc:
        return {"error": str(exc)}


def analyze_node(state: AgentState) -> dict:
    if state.get("error"):
        return {}

    content = state.get("content") or ""
    instructions = state.get("instructions")
    prompt = content[:8000]  # guard against oversized prompts
    if instructions:
        prompt = f"Additional instructions: {instructions}\n\n---\n\n{prompt}"

    client = get_ollama_client()
    try:
        raw = client.generate(prompt=prompt, system=_SYSTEM_PROMPT)
    except OllamaError as exc:
        return {"error": f"LLM analysis failed: {exc}"}

    severity, summary = _parse_llm_output(raw)
    return {"analysis": raw, "severity": severity, "summary_text": summary}


def decide_node(state: AgentState) -> dict:
    if state.get("error"):
        return {"decision": "end"}

    task_type = state.get("task_type", "log_analysis")
    severity = state.get("severity", "info")

    if task_type == "report":
        return {"decision": "report"}
    if state.get("trigger_n8n_workflow"):
        return {"decision": "workflow"}
    if state.get("notify_emails") and severity in {"warning", "critical"}:
        return {"decision": "report"}  # generate a report first, then email it
    if state.get("notify_emails"):
        return {"decision": "email"}
    return {"decision": "end"}


def route_decision(state: AgentState) -> str:
    return state.get("decision", "end")


def generate_report_node(state: AgentState) -> dict:
    try:
        title = f"{state.get('task_type', 'log_analysis')}-report"
        body = state.get("analysis") or state.get("content", "")
        path = report_service.generate_report(title=title, content=body, fmt="markdown")
        db_service.save_report(title=title, fmt="markdown", file_path=str(path), summary=body[:500])
        return {"report_path": str(path)}
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Report generation failed")
        return {"error": f"Report generation failed: {exc}"}


def send_email_node(state: AgentState) -> dict:
    recipients = state.get("notify_emails") or []
    if not recipients:
        return {"email_sent": False}

    severity = state.get("severity", "info")
    subject = f"[AIOps][{severity.upper()}] Automated analysis result"
    body = state.get("analysis") or state.get("content", "")
    attachments = [state["report_path"]] if state.get("report_path") else []

    try:
        send_email(to=recipients, subject=subject, body=body, attachment_paths=attachments)
        db_service.save_email_log(recipients, subject, attachments, success=True)
        return {"email_sent": True}
    except EmailServiceError as exc:
        db_service.save_email_log(recipients, subject, attachments, success=False, error=str(exc))
        return {"email_sent": False, "error": f"Email send failed: {exc}"}


def trigger_workflow_node(state: AgentState) -> dict:
    workflow_name = state.get("trigger_n8n_workflow")
    if not workflow_name:
        return {"workflow_triggered": False}

    payload = {
        "task_type": state.get("task_type"),
        "severity": state.get("severity"),
        "analysis": state.get("analysis"),
        "file_path": state.get("file_path"),
        "notify_emails": state.get("notify_emails"),
    }
    try:
        client = get_n8n_client()
        status_code, response_body = client.trigger_webhook(workflow_name, payload)
        return {
            "workflow_triggered": status_code < 400,
            "n8n_response": response_body,
        }
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("n8n workflow trigger failed")
        return {"workflow_triggered": False, "error": f"n8n trigger failed: {exc}"}


# --- Graph assembly ------------------------------------------------------


def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("ingest", ingest_node)
    graph.add_node("analyze", analyze_node)
    graph.add_node("decide", decide_node)
    graph.add_node("generate_report", generate_report_node)
    graph.add_node("send_email", send_email_node)
    graph.add_node("trigger_workflow", trigger_workflow_node)

    graph.set_entry_point("ingest")
    graph.add_edge("ingest", "analyze")
    graph.add_edge("analyze", "decide")

    graph.add_conditional_edges(
        "decide",
        route_decision,
        {
            "report": "generate_report",
            "email": "send_email",
            "workflow": "trigger_workflow",
            "end": END,
        },
    )

    # After generating a report, always attempt the email step (it's a no-op
    # if no recipients were requested).
    graph.add_edge("generate_report", "send_email")
    graph.add_edge("send_email", END)
    graph.add_edge("trigger_workflow", END)

    return graph.compile()


_compiled_graph = None


def get_compiled_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph


def run_decision_engine(initial_state: AgentState) -> AgentState:
    """Synchronous entrypoint used by the API layer."""
    graph = get_compiled_graph()
    final_state = graph.invoke(initial_state)
    return final_state
