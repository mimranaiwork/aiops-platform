# Architecture

## Goals

- **Fully on-prem.** No component requires an external/cloud API call.
  All AI reasoning happens locally via Ollama.
- **Replace manual ops tasks.** Log analysis, report writing, and email
  notifications that a human currently does by hand are automated.
- **Composable.** LangGraph handles "what should happen next" (decisions),
  n8n handles "how a multi-step process runs" (workflow execution), and
  the backend exposes both as a simple REST API any of: an internal UI,
  n8n, scripts, or future integrations (Jira, GitLab) can call.

## Components

### 1. Backend (FastAPI) — `backend/app`

The single on-prem service that everything else talks to.

| Module | Responsibility |
|---|---|
| `graph/decision_engine.py` | LangGraph state machine: ingest → analyze → decide → act |
| `services/ollama_client.py` | HTTP client for the local Ollama LLM |
| `services/n8n_client.py` | Triggers n8n webhook workflows |
| `services/email_service.py` | SMTP email sending with attachments |
| `services/file_service.py` | Sandboxed file read/tail/search/list |
| `services/report_service.py` | Generates Markdown/JSON/CSV/PDF reports |
| `services/db_service.py` | Persistence helpers (task runs, reports, emails) |
| `api/routes_*.py` | REST endpoints (see below) |
| `scheduler.py` | In-process cron job for routine housekeeping scans |

### 2. LangGraph decision engine — the "brain"

```
        ┌────────┐      ┌─────────┐      ┌────────┐
 input ─► ingest  ├─────►│ analyze ├─────►│ decide │
        └────────┘      └─────────┘      └───┬────┘
                                              │
              ┌───────────────┬──────────────┼───────────────┐
              ▼               ▼              ▼               ▼
       generate_report   send_email   trigger_workflow       END
              │               │              │
              └──────►send_email             END
                          │
                         END
```

- **ingest** — reads a file (tailed log, uploaded file) or accepts raw
  text content.
- **analyze** — sends the content to Ollama with a fixed system prompt
  that asks for a severity rating (`INFO`/`WARNING`/`CRITICAL`), a plain
  summary, and a recommended action.
- **decide** — pure routing logic based on `task_type`, parsed severity,
  and what the caller asked for (`notify_emails`, `trigger_n8n_workflow`).
- **generate_report / send_email / trigger_workflow** — the actual side
  effects: write a file under `REPORTS_DIR`, send SMTP mail, or POST to
  an n8n webhook.

Every node returns a **partial state update** (the LangGraph pattern),
so the graph is easy to extend — e.g. add a `create_jira_ticket` node and
route to it from `decide` for the Jira roadmap item.

### 3. Ollama — local LLM reasoning

Runs as its own container (`ollama/ollama`). The backend only ever talks
to it over the internal Docker network (`http://ollama:11434`); nothing
is sent off-box. Swap models by changing `OLLAMA_MODEL` in `.env` and
re-running `scripts/pull-ollama-model.sh`.

### 4. n8n — workflow & task execution

n8n owns:
- **Scheduling** (cron-triggered scans — see `daily-log-summary.json`)
- **Multi-step orchestration** (e.g. "if severity is high, read the report
  file from disk and attach it to an email" — see `error-alert-email.json`)
- **On-demand workflows** triggered by webhook from other systems
  (e.g. `report-generation.json`)

n8n calls back into the backend's REST API for anything that needs the
LLM or the database; the backend can also call n8n webhooks directly from
the `trigger_workflow` LangGraph node. This two-way relationship is what
makes "AI reasoning" (LangGraph/Ollama) and "workflow execution" (n8n)
composable rather than tangled together.

### 5. Database — Postgres (prod) / SQLite (dev)

Three simple tables: `task_runs` (every decision-engine execution),
`reports` (generated report metadata), `email_logs` (every email sent,
success or failure) — giving the ops team an audit trail of everything
the AI assistant has done.

## REST API surface

All endpoints are under `/api/v1` and (outside development) require an
`X-API-Key` header matching `INTERNAL_API_KEY`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness + dependency status (Ollama, n8n) |
| POST | `/analyze` | Run the full decision engine on a file/content |
| POST | `/reports/generate` | Generate a report directly (no LLM call) |
| POST | `/email/send` | Send an email directly (no LLM call) |
| POST | `/workflows/trigger/{name}` | Trigger an n8n webhook workflow |
| GET | `/tasks` / `/tasks/{id}` | Task run history |

Interactive Swagger docs are always available at `/docs` on the backend.

## Data flow example: a critical error in a log

1. n8n's **Daily 8am Trigger** (or a real-time file watcher you add)
   fires and calls `POST /api/v1/analyze` with the log path and the ops
   team's email addresses.
2. The LangGraph engine tails the log, sends it to Ollama, which returns
   `SEVERITY: CRITICAL`.
3. `decide` routes to `generate_report` (since severity ≥ warning and
   recipients were given) → a Markdown report is written to
   `REPORTS_DIR`.
4. `send_email` attaches that report and emails the ops team.
5. The whole run — severity, summary, report path, email success — is
   persisted to `task_runs` for audit/history.

## Security model (see `docs/DEPLOYMENT.md` for full detail)

- Internal API calls (n8n → backend) are protected by a shared
  `X-API-Key` header.
- File access is sandboxed to `LOG_WATCH_DIR` / `UPLOADS_DIR` — the file
  service rejects any path outside those directories.
- All inter-service traffic stays on the internal Docker network; only
  the backend API, n8n UI, and (optionally) Ollama ports are exposed,
  and only Ollama's needs to ever be reachable beyond the host for
  multi-node setups.
