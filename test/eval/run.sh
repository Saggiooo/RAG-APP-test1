#!/usr/bin/env bash
# Esegue uno script Python di valutazione dentro il container del motore RAG,
# che ha gia' numpy, scipy, scikit-learn, pandas e requests. Le dipendenze solo
# di valutazione (SDK anthropic) si installano al volo nel container temporaneo.
# Uso: test/eval/run.sh test/eval/<script>.py [argomenti...]
# Le chiavi API (ANTHROPIC_API_KEY, OPENAI_API_KEY) passano solo dall'ambiente
# del terminale che lancia lo script: non vengono lette da file ne' salvate.
set -euo pipefail
cd "$(dirname "$0")/../.."
docker compose run --rm --no-deps -T \
  -v "$PWD:/repo" -w /repo \
  -e RAG_ENGINE_URL=http://rag-engine:8906 \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -e OPENAI_API_KEY="${OPENAI_API_KEY:-}" \
  -e ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:-}" \
  rag-engine sh -c 'pip install -q --disable-pip-version-check -r test/eval/requirements-eval.txt >/dev/null 2>&1 || echo "ATTENZIONE: installazione dipendenze di valutazione fallita" >&2; exec python "$@"' _ "$@"
