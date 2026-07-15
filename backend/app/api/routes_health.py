from fastapi import APIRouter

from app.services.n8n_client import get_n8n_client
from app.services.ollama_client import get_ollama_client

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    ollama_ok = get_ollama_client().is_healthy()
    n8n_ok = get_n8n_client().is_healthy()
    return {
        "status": "ok",
        "dependencies": {
            "ollama": "up" if ollama_ok else "unreachable",
            "n8n": "up" if n8n_ok else "unreachable",
        },
    }
