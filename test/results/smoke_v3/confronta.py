"""Confronto della terza prova breve: qwen3:8b contro gpt-6-luna come generatore.

Stesse 14 domande, stesse 8 pipeline, stesso recupero: cambia solo il generatore.
Stampa le metriche automatiche per run, il confronto con la seconda prova (qwen) e,
domanda per domanda, le risposte distinte di ciascun generatore con le pipeline che le
hanno date (serve alla valutazione manuale). Uso:

    python3 test/results/smoke_v3/confronta.py
"""

from __future__ import annotations

import csv
import glob
import statistics as st
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIPELINES = [
    "bm25_only", "dense_naive", "hybrid_rrf", "hybrid_reranked",
    "agentic_iterative", "adaptive_selective", "escalation_cascade", "selective_multimodal",
]
SHORT = dict(zip(PIPELINES, ["bm25", "dense", "rrf", "rerank", "agent", "adapt", "casc", "multi"]))


def load(pattern: str) -> dict[tuple[str, str], dict]:
    paths = sorted(glob.glob(str(pattern)))
    if not paths:
        return {}
    rows = csv.DictReader(open(paths[-1], encoding="utf-8"))
    return {(r["question_id"], r["pipeline_requested"]): r for r in rows}


def mean(rows, key):
    values = [float(r[key]) for r in rows if r.get(key) not in ("", None)]
    return st.fmean(values) if values else float("nan")


def table(name: str, data: dict) -> None:
    print(f"\n## {name}")
    print(f"{'pipeline':22} {'err':>3} {'pagina':>6} {'chunk':>5} {'F1':>5} {'lat':>5} {'gen':>5} {'vis':>3} {'img':>3} {'scart':>5} {'$vis':>8} {'$gen':>8}")
    for p in PIPELINES:
        rows = [r for (q, pp), r in data.items() if pp == p]
        if not rows:
            continue
        vis = [r for r in rows if int(float(r.get("vision_calls") or 0)) > 0]
        print(
            f"{p:22} {sum(bool(r['error']) for r in rows):3d} {mean(rows, 'page_recall'):6.2f} {mean(rows, 'chunk_recall'):5.2f} "
            f"{mean(rows, 'answer_token_f1'):5.2f} {mean(rows, 'total_latency_sec'):5.1f} {mean(rows, 'generation_latency_sec'):5.1f} "
            f"{len(vis):3d} {sum(int(r.get('vision_images_sent') or 0) for r in vis):3d} "
            f"{sum(r.get('visual_discarded') == 'True' for r in vis):5d} "
            f"{sum(float(r.get('vision_cost_usd') or 0) for r in rows):8.5f} {sum(float(r.get('generation_cloud_cost_usd') or 0) for r in rows):8.5f}"
        )


def main() -> None:
    qwen = load(ROOT / "qwen3_8b" / "pipelines_*" / "results.csv")
    luna = load(ROOT / "gpt-6-luna" / "pipelines_*" / "results.csv")
    v2 = load(ROOT.parent / "smoke_v2" / "pipelines_*" / "results.csv")
    if qwen:
        table("qwen3:8b (terza prova)", qwen)
        same = defaultdict(int)
        for key, row in qwen.items():
            if key in v2:
                same[key[1]] += row["answer"].strip() == v2[key]["answer"].strip()
        print("\nRisposte qwen identiche alla seconda prova:", {SHORT[p]: f"{same[p]}/14" for p in PIPELINES if p in same})
    if luna:
        table("gpt-6-luna (terza prova, classe cloud-model)", luna)
    questions = sorted({q for q, _ in (qwen or luna)})
    print("\n## Risposte per domanda")
    for q in questions:
        any_row = (qwen or luna).get((q, PIPELINES[0])) or next(r for (qq, _), r in (qwen or luna).items() if qq == q)
        print(f"\n##### {q} [{any_row['category']}] {any_row['question']}\nATTESA: {any_row['ground_truth']}")
        for label, data in (("QWEN", qwen), ("LUNA", luna)):
            groups: dict[str, list[str]] = defaultdict(list)
            for p in PIPELINES:
                row = data.get((q, p))
                if row:
                    groups[row["answer"].strip()].append(SHORT[p])
            for index, (answer, names) in enumerate(groups.items()):
                print(f"  {label}-{chr(65 + index)} {','.join(names)}: {answer[:700]}".replace("\n", " "))


if __name__ == "__main__":
    main()
