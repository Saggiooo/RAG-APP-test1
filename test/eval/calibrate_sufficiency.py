"""Taratura della confidence di sufficienza dell'evidenza (heuristic_v2) sul solo VALIDATION.

La formula ``heuristic_v1`` (stessa forma e stessi pesi in ``evidence_sufficiency`` e nel gate
della cascata) normalizzava la similarita' densa su 0,45-0,80 e il margine su 0,12. Con E5 la
similarita' del primo passaggio sta sempre tra 0,80 e 0,94 e il margine sotto 0,07: la
confidence satura e l'evidenza risulta "sufficiente" nel 100% dei casi, per cui adaptive,
agentic, multimodale e cascata non si adattano mai.

``heuristic_v2`` cambia SOLO le costanti di normalizzazione e le soglie, non la forma ne' i pesi:
- similarita' densa normalizzata tra il 10o e il 90o percentile osservato in validation;
- margine normalizzato sul suo 90o percentile;
- due soglie (indice di Youden, etichetta = "l'evidenza contiene un chunk gold"): una per
  l'evidenza senza punteggio del reranker (dense, rrf, sonda della adaptive), una per quella
  riordinata dal reranker (la formula ha un'altra scala quando il reranker c'e').

Input: ``signals_validation.csv`` di ``sufficiency_signals.py``. Output: ``sufficiency_calibration.json``.

    test/eval/run.sh test/eval/calibrate_sufficiency.py --signals test/results/calibrazione_sufficienza
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

V1 = {"dense_low": 0.45, "dense_span": 0.35, "margin_scale": 0.12,
      "threshold_text": {"hybrid_rrf": 0.62, "dense_naive": 0.62}, "threshold_reranked": 0.52}


def value(text: str) -> float | None:
    return None if text in ("", None) else float(text)


def confidence(row: dict, dense_low: float, dense_span: float, margin_scale: float) -> float:
    best = value(row["best_dense"]) or 0.0
    margin = value(row["dense_margin"])
    margin = best if margin is None else margin
    rerank = value(row["best_reranker"])
    return (0.45 * max(0.0, min(1.0, (best - dense_low) / dense_span))
            + 0.15 * max(0.0, min(1.0, margin / margin_scale))
            + 0.15 * min(1.0, int(row["evidence_count"]) / 3.0)
            + 0.25 * (0.5 if rerank is None else 1.0 / (1.0 + math.exp(-rerank))))


def youden(scores: np.ndarray, labels: np.ndarray) -> tuple[float, float]:
    best_j, best_t = -1.0, float(scores.max())
    for threshold in sorted(set(scores.tolist())):
        predicted = scores >= threshold
        tpr = (predicted & (labels == 1)).sum() / max(1, (labels == 1).sum())
        fpr = (predicted & (labels == 0)).sum() / max(1, (labels == 0).sum())
        if tpr - fpr > best_j:
            best_j, best_t = float(tpr - fpr), float(threshold)
    return best_t, best_j


def report(scores: np.ndarray, labels: np.ndarray, threshold: float) -> dict:
    predicted = scores >= threshold
    positives = max(1, int((labels == 1).sum()))
    return {
        "n": int(len(labels)),
        "auroc": round(float(roc_auc_score(labels, scores)), 4) if len(set(labels.tolist())) == 2 else None,
        "threshold": round(threshold, 4),
        "sufficient_rate": round(float(predicted.mean()), 4),
        "precision": round(float((predicted & (labels == 1)).sum() / max(1, predicted.sum())), 4),
        "recall": round(float((predicted & (labels == 1)).sum() / positives), 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--signals", required=True, help="cartella con signals_validation.csv")
    args = parser.parse_args()
    folder = Path(args.signals)
    rows = list(csv.DictReader(open(folder / "signals_validation.csv", encoding="utf-8")))
    meta = json.loads((folder / "signals_meta.json").read_text(encoding="utf-8"))
    if meta.get("split") != "validation":
        sys.exit("I segnali devono venire dal solo validation")

    dense = np.array([value(r["best_dense"]) for r in rows if value(r["best_dense"]) is not None])
    margins = np.array([value(r["dense_margin"]) for r in rows if value(r["dense_margin"]) is not None])
    low, high = float(np.percentile(dense, 10)), float(np.percentile(dense, 90))
    params = {"dense_low": round(low, 4), "dense_span": round(high - low, 4),
              "margin_scale": round(float(np.percentile(margins, 90)), 4)}

    def scored(names):
        subset = [r for r in rows if r["retrieval"] in names]
        labels = np.array([int(r["label"]) for r in subset])
        v2 = np.array([confidence(r, params["dense_low"], params["dense_span"], params["margin_scale"]) for r in subset])
        v1 = np.array([confidence(r, V1["dense_low"], V1["dense_span"], V1["margin_scale"]) for r in subset])
        return labels, v1, v2

    text_names, reranked_names = ("hybrid_rrf", "dense_naive"), ("hybrid_reranked",)
    labels_t, _, v2_t = scored(text_names)
    labels_r, _, v2_r = scored(reranked_names)
    threshold_text, j_text = youden(v2_t, labels_t)
    threshold_reranked, j_reranked = youden(v2_r, labels_r)

    per_retrieval = {}
    for name in text_names + reranked_names:
        labels, v1, v2 = scored((name,))
        v1_threshold = V1["threshold_text"].get(name, V1["threshold_reranked"])
        per_retrieval[name] = {
            "heuristic_v1": report(v1, labels, v1_threshold),
            "heuristic_v2": report(v2, labels, threshold_reranked if name in reranked_names else threshold_text),
        }
    # adaptive: la confidence della sonda (rrf, senza reranker) predice se basta il recupero denso?
    by_key = {(r["question_id"], r["retrieval"]): r for r in rows}
    questions = sorted({r["question_id"] for r in rows})
    probe = np.array([confidence(by_key[q, "hybrid_rrf"], params["dense_low"], params["dense_span"], params["margin_scale"]) for q in questions])
    dense_ok = np.array([int(by_key[q, "dense_naive"]["label"]) for q in questions])
    chosen = probe >= threshold_text

    result = {
        "name": "heuristic_v2",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "signals": {k: meta[k] for k in ("dataset", "dataset_sha256", "project_id", "questions", "top_k", "label")},
        "method": "stessa forma e stessi pesi di heuristic_v1; ritarate normalizzazione (p10-p90 della similarita' densa, p90 del margine) e soglie (Youden)",
        "params": {**params, "threshold_text": round(threshold_text, 4), "threshold_reranked": round(threshold_reranked, 4)},
        "youden_j": {"text": round(j_text, 4), "reranked": round(j_reranked, 4)},
        "per_retrieval": per_retrieval,
        "adaptive_probe": {
            "auroc_probe_vs_dense_has_gold": round(float(roc_auc_score(dense_ok, probe)), 4),
            "chooses_dense_rate": round(float(chosen.mean()), 4),
            "dense_has_gold_when_chosen": round(float(dense_ok[chosen].mean()), 4) if chosen.any() else None,
            "dense_has_gold_otherwise": round(float(dense_ok[~chosen].mean()), 4) if (~chosen).any() else None,
        },
        "caveat": "49 domande di validation: soglie ottimistiche sul campione di taratura; la verifica onesta e' il test.",
    }
    (folder / "sufficiency_calibration.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("params", "youden_j", "adaptive_probe")}, indent=1))
    for name, item in per_retrieval.items():
        a, b = item["heuristic_v1"], item["heuristic_v2"]
        print(f"{name:16} AUROC {a['auroc']} -> {b['auroc']} | sufficienti {a['sufficient_rate']:.0%} -> {b['sufficient_rate']:.0%} | precisione {a['precision']:.0%} -> {b['precision']:.0%} | recall {a['recall']:.0%} -> {b['recall']:.0%}")


if __name__ == "__main__":
    main()
