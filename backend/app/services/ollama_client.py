"""
Ollama client — local LLM reasoning engine.

Talks to the Ollama HTTP API (default http://ollama:11434 inside docker-compose).
No data ever leaves the on-prem network: this is the core requirement of the
platform (fully on-prem AI Ops automation).
"""
import logging

import requests

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, base_url: str | None = None, model: str | None = None, timeout: int | None = None):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL
        self.timeout = timeout or settings.OLLAMA_TIMEOUT_SECONDS

    def generate(self, prompt: str, system: str | None = None, model: str | None = None) -> str:
        """Single-shot text generation. Returns the model's plain-text response."""
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": model or self.model,
            "prompt": prompt,
            "stream": False,
        }
        if system:
            payload["system"] = system

        try:
            resp = requests.post(url, json=payload, timeout=self.timeout)
            resp.raise_for_status()
        except requests.RequestException as exc:
            logger.error("Ollama request failed: %s", exc)
            raise OllamaError(f"Could not reach Ollama at {self.base_url}: {exc}") from exc

        data = resp.json()
        return data.get("response", "").strip()

    def chat(self, messages: list[dict], model: str | None = None) -> str:
        """Multi-turn chat completion. `messages` is a list of {role, content} dicts."""
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": model or self.model,
            "messages": messages,
            "stream": False,
        }
        try:
            resp = requests.post(url, json=payload, timeout=self.timeout)
            resp.raise_for_status()
        except requests.RequestException as exc:
            logger.error("Ollama chat request failed: %s", exc)
            raise OllamaError(f"Could not reach Ollama at {self.base_url}: {exc}") from exc

        data = resp.json()
        return data.get("message", {}).get("content", "").strip()

    def is_healthy(self) -> bool:
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return resp.status_code == 200
        except requests.RequestException:
            return False


def get_ollama_client() -> OllamaClient:
    return OllamaClient()
