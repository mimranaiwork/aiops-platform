#!/usr/bin/env bash
# Quick health check across all platform components.
set -uo pipefail

echo "== Backend API =="
curl -sf http://localhost:8000/api/v1/health && echo "" || echo "UNREACHABLE"

echo ""
echo "== Ollama =="
curl -sf http://localhost:11434/api/tags >/dev/null && echo "OK" || echo "UNREACHABLE"

echo ""
echo "== n8n =="
curl -sf http://localhost:5678/healthz >/dev/null && echo "OK" || echo "UNREACHABLE"

echo ""
echo "== Docker container status =="
docker compose ps
