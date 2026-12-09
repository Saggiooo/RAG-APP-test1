#!/usr/bin/env bash
# Prova breve del benchmark: 14 domande del validation (2 per categoria), 8 pipeline,
# 1 ripetizione, progetto 2, generatore qwen3:8b.
# La chiave OpenAI (solo per la visione cloud) si incolla nel prompt nascosto: resta
# nell'ambiente di questo processo, non viene mostrata, scritta su file o salvata.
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
test/eval/run.sh test/benchmark_pipelines.py \
  --dataset test/results/smoke/dataset_smoke.csv \
  --project-id 2 \
  --model qwen3:8b \
  --repetitions 1 \
  --results-dir test/results/smoke 2>&1 | tee test/results/smoke/console.log
echo "PROVA BREVE TERMINATA"
