#!/usr/bin/env bash
# One-shot bootstrap for the AIOps Automation Platform.
# Usage: ./scripts/setup.sh
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  echo "==> No .env found. Copying .env.example -> .env"
  cp .env.example .env
  echo "    Edit .env now with your real SMTP / Postgres / n8n secrets, then re-run this script."
fi

echo "==> Pulling and starting containers (ollama, postgres, n8n, backend)..."
docker compose up -d

echo "==> Waiting for Ollama to become ready..."
until docker exec aiops-ollama ollama list >/dev/null 2>&1; do
  printf '.'
  sleep 2
done
echo " ready."

echo "==> Pulling the configured Ollama model (this can take a while the first time)..."
./scripts/pull-ollama-model.sh

echo "==> Waiting for the backend API to become healthy..."
until curl -sf http://localhost:8000/api/v1/health >/dev/null 2>&1; do
  printf '.'
  sleep 2
done
echo " ready."

echo ""
echo "==> Stack is up:"
echo "    Backend API:   http://localhost:8000/docs"
echo "    n8n UI:        http://localhost:5678"
echo ""
echo "==> Next steps:"
echo "    1. Log into n8n and import the workflows in ./n8n/workflows/ (Workflows -> Import from File)"
echo "    2. Configure an SMTP credential in n8n named 'AIOps SMTP' for the alert-email workflow"
echo "    3. Copy real log files into the aiops_logs volume / mount, or point LOG_WATCH_DIR at your logs"
echo "    See docs/INSTALLATION.md for the full walkthrough."
