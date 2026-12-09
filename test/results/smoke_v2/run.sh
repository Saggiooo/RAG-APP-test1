#!/usr/bin/env bash
# Seconda prova breve, identica alla prima (test/results/smoke): 14 domande del
# validation (2 per categoria), 8 pipeline, 1 ripetizione, progetto 2, qwen3:8b.
# Cambia solo il codice: scarto dell'evidenza visuale insufficiente, riscaldamento
# per pipeline, tempi interni Ollama, token e costo della visione.
# La chiave OpenAI (solo visione) si incolla nel prompt nascosto: resta nell'ambiente
# di questo processo, non viene mostrata, scritta su file o salvata.
set -euo pipefail
cd "$(dirname "$0")/../../.."
if [ -z "${OPENAI_API_KEY:-}" ]; then
  printf 'Incolla la chiave OpenAI e premi Invio (non viene mostrata): '
  IFS= read -rs OPENAI_API_KEY
  echo
  export OPENAI_API_KEY
fi
if [ -z "${OPENAI_API_KEY:-}" ]; then
  echo "Nessuna chiave: la visione cloud resterebbe spenta. Interrotto." >&2
  exit 1
fi
OUT=test/results/smoke_v2
{ git rev-parse HEAD; git status --short; git diff --stat; } > "$OUT/git_state.txt"
git diff > "$OUT/code_diff.patch"
test/eval/run.sh test/benchmark_pipelines.py \
  --dataset test/results/smoke/dataset_smoke.csv \
  --project-id 2 \
  --model qwen3:8b \
  --repetitions 1 \
  --results-dir "$OUT" 2>&1 | tee "$OUT/console.log"
echo "SECONDA PROVA TERMINATA"
