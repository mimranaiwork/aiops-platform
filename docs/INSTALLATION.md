# Installation Guide

This guide gets the full on-prem stack (Ollama + n8n + Postgres + backend)
running on a single server. For multi-node / production hardening, see
`docs/DEPLOYMENT.md`.

## 1. Prerequisites

| Requirement | Notes |
|---|---|
| Docker Engine ≥ 24 | with the `docker compose` plugin (not the old `docker-compose` v1) |
| 4+ CPU cores | more if running larger Ollama models |
| 8 GB RAM minimum | 16 GB+ recommended if using models larger than 8B params |
| 20 GB+ free disk | Ollama models alone can be several GB each |
| Open ports | `8000` (backend), `5678` (n8n UI), `11434` (Ollama — internal only by default) |
| SMTP credentials | for the email-sending feature (any internal or external SMTP relay) |

Optional (recommended for GPU acceleration of the LLM):
- NVIDIA GPU + NVIDIA Container Toolkit installed on the host.

Verify Docker is ready:

```bash
docker --version
docker compose version
```

## 2. Unpack and configure

```bash
unzip aiops-platform.zip
cd aiops-platform
cp .env.example .env
```

Edit `.env` and set, at minimum:

- `POSTGRES_PASSWORD`, `N8N_BASIC_AUTH_PASSWORD`, `N8N_ENCRYPTION_KEY`,
  `INTERNAL_API_KEY` — replace every `change-me` value with a real secret.
- `SMTP_HOST` / `SMTP_PORT` / `SMTP_USERNAME` / `SMTP_PASSWORD` /
  `SMTP_FROM_ADDRESS` — your real mail relay.
- `OLLAMA_MODEL` — the model to use (default `llama3.1:8b`; use a smaller
  model like `llama3.2:3b` on lower-spec hardware, or a larger one like
  `llama3.1:70b` if you have the GPU/RAM for it).

> Generate strong secrets quickly with: `openssl rand -hex 32`

## 3. Build and start the stack

```bash
docker compose up -d --build
```

This starts four containers:

- `aiops-postgres` — shared database for n8n + the backend
- `aiops-ollama` — local LLM runtime
- `aiops-n8n` — workflow engine
- `aiops-backend` — the FastAPI + LangGraph decision engine

Check everything is running:

```bash
docker compose ps
```

All four should show `Up` (postgres/ollama as `healthy` once their
healthchecks pass).

## 4. Pull the LLM model

The Ollama container starts empty — you need to pull at least one model
before analysis will work:

```bash
./scripts/pull-ollama-model.sh
```

This reads `OLLAMA_MODEL` from `.env` and pulls it into the running
container. Re-run it any time you change the model. First pull can take
several minutes depending on model size and network speed.

## 5. Verify the backend

```bash
curl http://localhost:8000/api/v1/health
```

Expected (once the model has finished pulling):

```json
{"status": "ok", "dependencies": {"ollama": "up", "n8n": "up"}}
```

Or run the bundled script, which also prints container status:

```bash
./scripts/healthcheck.sh
```

Open the interactive API docs at **http://localhost:8000/docs** to try
endpoints directly from the browser.

## 6. Run your first analysis

A sample log is included under `sample_data/app.log`. Copy it into the
backend's log volume so the API can read it:

```bash
docker cp sample_data/app.log aiops-backend:/data/logs/app.log
```

Then trigger an analysis:

```bash
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{
        "file_path": "/data/logs/app.log",
        "task_type": "log_analysis",
        "notify_emails": ["you@yourcompany.com"]
      }'
```

You should get back a JSON response with a `severity`, a `summary`
(the LLM's analysis), a `report_path`, and `email_sent: true` (assuming
your SMTP settings in `.env` are correct).

## 7. Set up n8n

1. Open **http://localhost:5678** and log in with the
   `N8N_BASIC_AUTH_USER` / `N8N_BASIC_AUTH_PASSWORD` you set in `.env`.
2. Go to **Credentials → New** and add an **SMTP** credential named
   exactly `AIOps SMTP` (the bundled `error-alert-email` workflow
   references this name) using the same SMTP details from `.env`.
3. Go to **Workflows → Import from File** and import each file in
   `n8n/workflows/`:
   - `daily-log-summary.json`
   - `error-alert-email.json`
   - `report-generation.json`
4. Open each imported workflow and click **Activate** (top right) once
   you're happy with its configuration. By default they're imported
   inactive so you can review/edit first.
5. In the **Analyze Log (LangGraph Engine)** node of
   `daily-log-summary.json`, update the hard-coded `file_path` and
   `notify_emails` to match your real log location and team.
6. The HTTP Request nodes expect an `AIOPS_INTERNAL_API_KEY` environment
   variable inside the n8n container matching your backend's
   `INTERNAL_API_KEY`. Add it to the `n8n` service's `environment:` block
   in `docker-compose.yml` (or via n8n's own env var settings) and
   restart: `docker compose up -d n8n`.

## 8. Point it at your real logs

Two options:

- **Bind-mount your real log directory** into the backend and n8n
  containers by editing `docker-compose.yml`:
  ```yaml
  volumes:
    - /var/log/your-app:/data/logs:ro
  ```
  instead of the named `aiops_logs` volume, then `docker compose up -d`.
- **Copy/sync files in** with `docker cp` or a scheduled `rsync` job —
  simplest for a first pilot, less ideal for production (see
  `docs/DEPLOYMENT.md` for the recommended approach).

## Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `health` shows `ollama: unreachable` | Model still pulling, or container not started — `docker compose logs ollama` |
| `health` shows `n8n: unreachable` | n8n still booting (first boot runs DB migrations) — `docker compose logs n8n` |
| `/analyze` returns `LLM analysis failed` | Ollama unreachable, or `OLLAMA_MODEL` not pulled yet |
| Email send fails with auth error | Check `SMTP_USERNAME`/`SMTP_PASSWORD` and whether your relay requires an app password |
| `n8n` HTTP Request nodes get 401 from backend | `INTERNAL_API_KEY` mismatch between `.env` and the n8n environment variable |
| Backend can't reach Postgres | Confirm `postgres` container is `healthy`: `docker compose ps` |

For deeper production setup (TLS, reverse proxy, backups, scaling,
secrets management), continue to **`docs/DEPLOYMENT.md`**.
