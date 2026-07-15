#!/usr/bin/env bash
# Pulls the Ollama model configured in .env (OLLAMA_MODEL) into the running
# ollama container. Re-run this any time you change OLLAMA_MODEL.
set -euo pipefail

cd "$(dirname "$0")/.."

MODEL="$(grep -E '^OLLAMA_MODEL=' .env 2>/dev/null | cut -d'=' -f2- || true)"
MODEL="${MODEL:-llama3.1:8b}"

echo "==> Pulling Ollama model: ${MODEL}"
docker exec aiops-ollama ollama pull "${MODEL}"
echo "==> Done. Installed models:"
docker exec aiops-ollama ollama list
