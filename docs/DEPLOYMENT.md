# Deployment Guide

Guidance for running the AIOps Automation Platform as a production,
on-prem service rather than a single-host pilot.

## 1. Topology recommendations

| Scale | Recommendation |
|---|---|
| Pilot / single team | Everything on one host via `docker compose` (as in INSTALLATION.md) |
| Department-wide | Same compose stack on a dedicated VM/bare-metal box with proper backups + TLS (this guide) |
| Multi-team / high volume | Split Ollama onto a GPU host; run backend as multiple replicas behind a load balancer; externalize Postgres to a managed/HA instance |

The backend is stateless aside from the database, so horizontal scaling
is just "run more `backend` containers behind a load balancer pointing at
the same Postgres and Ollama/n8n endpoints."

## 2. Reverse proxy and TLS

Put the backend and n8n behind an Nginx (or Caddy/Traefik) reverse proxy
so you can terminate TLS and avoid exposing raw container ports.

Example Nginx server blocks:

```nginx
server {
    listen 443 ssl;
    server_name aiops-api.yourcompany.internal;

    ssl_certificate     /etc/ssl/certs/aiops.crt;
    ssl_certificate_key /etc/ssl/private/aiops.key;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}

server {
    listen 443 ssl;
    server_name aiops-n8n.yourcompany.internal;

    ssl_certificate     /etc/ssl/certs/aiops.crt;
    ssl_certificate_key /etc/ssl/private/aiops.key;

    location / {
        proxy_pass http://127.0.0.1:5678;
        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

With a proxy in front, remove the host port bindings for `backend` and
`n8n` in `docker-compose.yml` (or bind them to `127.0.0.1` only) so they
aren't directly reachable from outside the host:

```yaml
ports:
  - "127.0.0.1:8000:8000"
```

Also tighten the backend's CORS policy in `app/main.py`
(`allow_origins=["*"]` → your actual internal domains) before exposing it
beyond localhost.

## 3. Secrets management

- Never commit `.env` to version control (`.gitignore` already excludes
  it).
- For anything beyond a single pilot host, move secrets out of `.env`
  and into your platform's secret manager (HashiCorp Vault, Docker
  Swarm/Kubernetes secrets, cloud KMS-backed secret stores, etc.), and
  inject them as environment variables at deploy time instead of a
  plaintext file on disk.
- Rotate `INTERNAL_API_KEY`, `N8N_ENCRYPTION_KEY`, and all SMTP/DB
  passwords on a regular schedule, and immediately after any suspected
  exposure. Note that rotating `N8N_ENCRYPTION_KEY` after n8n has stored
  credentials will require re-entering those credentials.
- Restrict the `X-API-Key` shared secret to internal callers only —
  it's a simple shared-secret check (see `app/api/deps.py`), not a
  full OAuth2 flow. For stricter environments, put mTLS or an API
  gateway with proper service identity in front of the backend instead.

## 4. Database: move to Postgres in production

The default `docker-compose.yml` already provisions Postgres for both
n8n and the backend — confirm `DATABASE_URL`/`BACKEND_DATABASE_URL` in
`.env` points at it (the default does) rather than falling back to
SQLite, which is fine for dev but not for multi-replica or
high-availability production use.

For larger deployments, point `BACKEND_DATABASE_URL` and n8n's
`DB_POSTGRESDB_*` variables at an externally managed/HA Postgres
instance instead of the bundled container, and remove the `postgres`
service from `docker-compose.yml`.

## 5. Backups

Back up three things on a schedule:

1. **Postgres data** (`postgres_data` volume) — task history, reports
   metadata, email logs, and all n8n workflow definitions/credentials.
   ```bash
   docker exec aiops-postgres pg_dumpall -U "$POSTGRES_USER" > backup-$(date +%F).sql
   ```
2. **n8n data volume** (`n8n_data`) — encryption key material and any
   binary workflow state not in Postgres.
3. **Generated reports** (`aiops_reports` volume) — if you need
   long-term retention of generated reports beyond what's referenced in
   the database.

Ollama models (`ollama_models` volume) don't need backing up — they can
always be re-pulled with `scripts/pull-ollama-model.sh`.

## 6. Monitoring & log rotation

- The backend exposes `GET /api/v1/health` — wire this into your
  existing monitoring (Nagios, Prometheus blackbox exporter, Uptime
  Kuma, etc.) with a 30–60s interval.
- Container logs go to Docker's logging driver by default. For
  production, configure log rotation in `docker-compose.yml`:
  ```yaml
  logging:
    driver: json-file
    options:
      max-size: "10m"
      max-file: "5"
  ```
  Add this block under each service.
- The platform's own task/report/email history lives in Postgres
  (`task_runs`, `reports`, `email_logs` tables) — query these directly
  or build a small dashboard over them for an audit trail.

## 7. Scaling the backend

The backend is stateless; to run multiple replicas:

```bash
docker compose up -d --scale backend=3
```

Put a load balancer (Nginx `upstream`, HAProxy, or your existing LB) in
front of the replicas. Be mindful that the in-process `scheduler.py` cron
job (daily log scan) will run independently on **every** replica if you
do this — either disable it on all but one replica via
`ENABLE_SCHEDULER=false`, or migrate that job into n8n (recommended: model
it as the `daily-log-summary.json` workflow instead, which already calls
the same `/analyze` endpoint and runs centrally in n8n regardless of how
many backend replicas you have).

## 8. Upgrade procedure

```bash
git pull               # or unzip the new release
docker compose pull    # refresh ollama/n8n/postgres base images
docker compose up -d --build
docker compose ps      # confirm all healthy
./scripts/healthcheck.sh
```

Database schema changes (new columns/tables) are created automatically
on backend startup via `init_db()` — this is additive-only (it won't
drop or alter existing columns), so for any breaking schema change,
write and run a migration manually before upgrading in place.

## 9. Security hardening checklist

- [ ] Firewall: only expose the reverse proxy's HTTPS port externally;
      keep `8000`, `5678`, `11434`, and `5432` bound to `127.0.0.1` or an
      internal-only network.
- [ ] All `.env` secrets rotated from the example defaults.
- [ ] `ENVIRONMENT=production` set, so `X-API-Key` enforcement is active.
- [ ] CORS origins in `app/main.py` restricted to known internal domains.
- [ ] n8n basic auth (or SSO via reverse proxy) enabled and enforced.
- [ ] SMTP credentials use a dedicated service account with least
      privilege (send-only, no mailbox access).
- [ ] File service sandbox (`LOG_WATCH_DIR`/`UPLOADS_DIR`) reviewed —
      don't point it at directories containing sensitive data the AI
      assistant shouldn't summarize/email.
- [ ] Backups (Section 5) scheduled and restore-tested at least once.

## 10. Extending toward the roadmap items

When you're ready to add Jira / GitLab / broader DevOps automation:

- **Jira**: add a `services/jira_client.py` (mirror the structure of
  `n8n_client.py`), add a `create_ticket` LangGraph node, and route to it
  from `decide` (e.g. `severity == "critical"` → file a ticket). n8n can
  alternatively own this entirely via its built-in Jira node if you'd
  rather keep ticket-creation logic out of the backend.
- **GitLab CI/CD**: expose a webhook receiver (either a new FastAPI route
  or an n8n Webhook node) that GitLab pipelines call on failure; feed the
  pipeline log through the same `/analyze` flow used for application
  logs.
- **Broader DevOps automation**: add new LangGraph nodes for
  approval-gated actions (e.g. a `request_approval` node that emails a
  team lead and pauses until an n8n workflow receives their response),
  keeping the same ingest → analyze → decide → act shape.
