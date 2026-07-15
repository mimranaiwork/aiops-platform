"""Shared FastAPI dependencies (auth, etc.)."""
from fastapi import Header, HTTPException, status

from app.config import get_settings

settings = get_settings()


def verify_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """
    Simple shared-secret check for internal callers (n8n nodes, scripts,
    other internal services). For production, put this service behind a
    reverse proxy and consider mTLS or a proper OAuth2 service-to-service
    flow — see docs/DEPLOYMENT.md.
    """
    if settings.ENVIRONMENT == "development":
        return  # relaxed for local development
    if x_api_key != settings.INTERNAL_API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key")
