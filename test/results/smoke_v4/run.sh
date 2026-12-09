#!/usr/bin/env bash
# Quarta prova breve: identica alla terza (stesse 14 domande, 8 pipeline, 1 ripetizione,
# progetto 2, prima qwen3:8b locale e poi gpt-6-luna cloud, serie separate). Cambia solo il
# codice del motore, con le modifiche del 09/12 sera: copertura lessicale nel trace del gate,
# salita su rifiuto della cascata limitata a 1 passo (CASCADE_REFUSAL_MAX_STEPS=1), niente
# riscaldamento con il generatore cloud. Serve a misurare le differenze rispetto alla terza.
# La chiave OpenAI si incolla nel prompt nascosto: resta nell'ambiente di questo
# processo, non viene mostrata, scritta su file o salvata. Costo atteso < 0,10 $.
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
OUT=test/results/smoke_v4
{ git rev-parse HEAD; git status --short; git diff --stat; } > "$OUT/git_state.txt"
git diff > "$OUT/code_diff.patch"
for MODEL in qwen3:8b gpt-6-luna; do
  NAME=$(echo "$MODEL" | tr ':.' '__')
  mkdir -p "$OUT/$NAME"
  echo "=== Generatore: $MODEL ==="
  test/eval/run.sh test/benchmark_pipelines.py \
    --dataset test/results/smoke/dataset_smoke.csv \
    --project-id 2 \
    --model "$MODEL" \
    --repetitions 1 \
    --results-dir "$OUT/$NAME" 2>&1 | tee "$OUT/$NAME/console.log"
done
echo "QUARTA PROVA TERMINATA"
