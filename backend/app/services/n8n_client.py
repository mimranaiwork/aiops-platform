"""
n8n client — triggers workflow & task execution.

n8n owns repetitive operational workflows (scheduled scans, multi-step
approvals, ticket creation, etc.). The backend triggers a named webhook
workflow and forwards a JSON payload; n8n nodes then call back into this
API (e.g. /api/v1/email/send, /api/v1/reports/generate) as needed.
"""
import logging

import requests

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class N8nClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None):
        self.base_url = (base_url or settings.N8N_BASE_URL).rstrip("/")
        self.api_key = api_key or settings.N8N_API_KEY

    def trigger_webhook(self, workflow_webhook_path: str, payload: dict) -> tuple[int, dict | str]:
        """
        Trigger an n8n workflow by its webhook path (the path you set on the
        Webhook node, e.g. "daily-log-summary"). Returns (status_code, response_body).
        """
        path = workflow_webhook_path.lstrip("/")
        url = f"{self.base_url}{settings.N8N_WEBHOOK_PATH_PREFIX}/{path}"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-N8N-API-KEY"] = self.api_key

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=30)
        except requests.RequestException as exc:
            logger.error("Failed to trigger n8n workflow at %s: %s", url, exc)
            raise

        try:
            body = resp.json()
        except ValueError:
            body = resp.text
        return resp.status_code, body

    def is_healthy(self) -> bool:
        try:
            resp = requests.get(f"{self.base_url}/healthz", timeout=5)
            return resp.status_code == 200
        except requests.RequestException:
            return False


def get_n8n_client() -> N8nClient:
    return N8nClient()
