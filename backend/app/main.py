"""
AIOps Automation Platform — backend entrypoint.

Wires together:
  - LangGraph decision engine (app.graph.decision_engine)
  - Ollama local LLM client (app.services.ollama_client)
  - n8n workflow client (app.services.n8n_client)
  - File system / Email / Database integrations (app.services.*)
  - REST API (app.api.*)
  - Background scheduler for repetitive jobs (app.scheduler)
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_analyze, routes_email, routes_health, routes_reports, routes_workflows
from app.config import get_settings
from app.db.base import init_db
from app.scheduler import shutdown_scheduler, start_scheduler

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_directories()
    init_db()
    start_scheduler()
    logger.info("%s started in '%s' environment", settings.APP_NAME, settings.ENVIRONMENT)
    yield
    shutdown_scheduler()
    logger.info("%s shutting down", settings.APP_NAME)


app = FastAPI(title=settings.APP_NAME, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this for production (see docs/DEPLOYMENT.md)
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_health.router, prefix=settings.API_PREFIX)
app.include_router(routes_analyze.router, prefix=settings.API_PREFIX)
app.include_router(routes_reports.router, prefix=settings.API_PREFIX)
app.include_router(routes_email.router, prefix=settings.API_PREFIX)
app.include_router(routes_workflows.router, prefix=settings.API_PREFIX)


@app.get("/")
def root():
    return {"service": settings.APP_NAME, "status": "running", "docs": "/docs"}
