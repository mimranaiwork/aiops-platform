# AIOps Automation Platform

A fully **on-prem** AI Ops automation platform that reduces manual work for
operations teams, developers, team leads, and dev managers — without any
data leaving your network.

It acts as an AI assistant that can:

- Open and analyze logs/files
- Generate summaries and reports using a **local** LLM (no cloud calls)
- Send automated emails with attachments
- Write structured reports (Markdown / JSON / CSV / PDF)
- Automate repetitive operational workflows on a schedule

## Architecture at a glance

```
 ┌────────────┐     ┌──────────────────────┐     ┌────────────────┐
 │   n8n      │◄───►│   Backend (FastAPI)  │◄───►│   Ollama       │
 │ Workflows  │     │   + LangGraph        │     │   Local LLM    │
 │ & Schedules│     │   Decision Engine    │     │   Reasoning    │
 └────────────┘     └──────────────────────┘     └────────────────┘
                            │        │
                     ┌──────┘        └──────┐
               ┌─────────────┐        ┌────────────┐
               │ Postgres /  │        │ File system │
               │ SQLite (DB) │        │ Email (SMTP)│
               └─────────────┘        └────────────┘
```

- **LangGraph** — the decision engine. A small graph of nodes
  (`ingest → analyze → decide → act`) that ingests a log/file, reasons
  about it with the local LLM, and decides whether to write a report,
  send an email, and/or trigger an n8n workflow.
- **Ollama** — runs the LLM entirely on your own hardware.
- **n8n** — owns scheduled and multi-step operational workflows (cron
  scans, approvals, notifications) and calls back into the backend API.
- **Integrations** — file system (read/tail/search logs), email (SMTP
  with attachments), a REST API, and a Postgres/SQLite database for task
  history, reports, and email logs.

See **`docs/ARCHITECTURE.md`** for the full data-flow diagram and component
breakdown.

## Quickstart

```bash
cd aiops-platform
cp .env.example .env        # edit with your real SMTP / secrets
docker compose up -d --build
./scripts/pull-ollama-model.sh
```

Then open:

- Backend API docs: http://localhost:8000/docs
- n8n: http://localhost:5678

Full step-by-step instructions: **`docs/INSTALLATION.md`**
Production hardening & rollout: **`docs/DEPLOYMENT.md`**

## Repository layout

```
aiops-platform/
├── backend/                 FastAPI + LangGraph decision engine
│   └── app/
│       ├── graph/           LangGraph nodes & state (the "brain")
│       ├── services/        Ollama, n8n, email, file, report, db clients
│       ├── api/              REST endpoints
│       └── db/               SQLAlchemy models
├── n8n/workflows/           Importable n8n workflow templates
├── sample_data/             Sample log file to try the system immediately
├── scripts/                 setup / model-pull / healthcheck scripts
├── docker-compose.yml        Full on-prem stack (ollama, n8n, postgres, backend)
├── .env.example
└── docs/
    ├── ARCHITECTURE.md
    ├── INSTALLATION.md
    └── DEPLOYMENT.md
```

## Try it without Docker (local dev)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL="sqlite:///./aiops.db"
export LOG_WATCH_DIR=../sample_data REPORTS_DIR=/tmp/reports UPLOADS_DIR=/tmp/uploads
export ENVIRONMENT=development
uvicorn app.main:app --reload
```

Then, with a local Ollama install running (`ollama serve`, `ollama pull
llama3.1:8b`), try:

```bash
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{"file_path": "'"$(pwd)/../sample_data/app.log"'", "task_type": "log_analysis"}'
```

## Future enhancements (roadmap)

The architecture is designed to extend cleanly into:

- **Jira ticket automation** — add an n8n node / backend service module
  calling the Jira REST API; trigger from the `decide` node in the
  decision engine (e.g. auto-create a ticket on CRITICAL severity).
- **GitLab CI/CD integration** — webhook from GitLab pipelines into n8n;
  backend analyzes failed pipeline logs the same way it analyzes app logs.
- **DevOps workflow automation** — additional LangGraph nodes for
  approvals, rollbacks, and infra-as-code triggers, all orchestrated
  through the same n8n workflow layer.

## Verified working

This codebase was built and smoke-tested end-to-end before packaging: the
backend boots, the LangGraph engine compiles and runs, the database layer
persists and serializes correctly, and report generation (Markdown/JSON/
CSV/PDF) and the file/email/n8n integrations all behave correctly —
including graceful, non-crashing error handling when Ollama or n8n are
unreachable. See `docs/INSTALLATION.md` for how to verify it in your own
environment.
