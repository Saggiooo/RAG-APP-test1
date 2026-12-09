#!/usr/bin/env bash
# Terza prova breve: stesse 14 domande della prima e della seconda, 8 pipeline,
# 1 ripetizione, progetto 2. Due run che differiscono SOLO per il generatore:
#   A) qwen3:8b locale (codice con le correzioni del 09/12: pagine CLIP solo con
#      intento visivo, giudice v2, simulazione allineata al motore);
#   B) gpt-6-luna cloud (risposta, piano e correzione di agentic): risultati di classe
#      "cloud-model", da tenere separati da quelli locali.
# Serve a capire quanto degli errori dipende dal generatore e quanto dal recupero.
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
OUT=test/results/smoke_v3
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
echo "TERZA PROVA TERMINATA"
