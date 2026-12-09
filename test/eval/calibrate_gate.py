"""Calibrazione della regola di arresto sul solo VALIDATION (passo 8).

Per ogni livello testuale si addestra una regressione logistica che stima
P(la risposta a questo livello e' corretta | feature dell'evidenza). La soglia di ogni
livello e' la piu' bassa che mantiene la precisione dell'arresto >= ``--target-precision``
(tra le domande in cui il gate dice "fermati", la quota di risposte corrette).

Produce:
- ``gate_logistic.json``: modello caricabile dal motore (CASCADE_GATE_MODEL);
- ``gate_query_only.json``: stesso procedimento con le sole feature della domanda
  (router di controllo: verifica che l'evidenza aggiunga informazione);
- ``calibration_report.json``: AUROC, Brier ed ECE out-of-fold per heuristic_v1,
  logistica e solo-domanda, piu' le soglie scelte.

Esempio:
    python test/eval/calibrate_gate.py --run test/results/pipelines_X \\
        --dataset test/dataset_tesi_split.csv --out test/results/pipelines_X/calibration
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cascade_sim import DEFAULT_VISUAL_POLICY, VISUAL_POLICIES, build_questions  # noqa: E402
from common import (  # noqa: E402
    QUERY_FEATURES,
    RETRIEVAL_FEATURES,
    TEXT_LEVELS,
    Run,
    load_dataset,
    answer_check_policy,
    answer_step_limit,
    load_judgments,
    split_of,
    write_json,
)


def ece(probabilities: np.ndarray, labels: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0.0, 1.0, bins + 1)
    total = 0.0
    for low, high in zip(edges[:-1], edges[1:]):
        mask = (probabilities >= low) & ((probabilities < high) if high < 1 else (probabilities <= high))
        if mask.any():
            total += mask.mean() * abs(probabilities[mask].mean() - labels[mask].mean())
    return float(total)


def quality(probabilities: np.ndarray, labels: np.ndarray) -> dict[str, float | None]:
    from sklearn.metrics import brier_score_loss, roc_auc_score

    both = len(set(labels.tolist())) == 2
    return {
        "auroc": float(roc_auc_score(labels, probabilities)) if both else None,
        "brier": float(brier_score_loss(labels, np.clip(probabilities, 0, 1))),
        "ece": ece(np.clip(probabilities, 0, 1), labels),
        "positive_rate": float(labels.mean()),
    }


def fit_level(x: np.ndarray, y: np.ndarray, c_value: float):
    from sklearn.linear_model import LogisticRegression

    mean = x.mean(axis=0)
    std = x.std(axis=0)
    std[std == 0] = 1.0
    model = LogisticRegression(C=c_value, max_iter=2000)
    model.fit((x - mean) / std, y)
    weights = model.coef_[0] / std
    intercept = float(model.intercept_[0] - np.sum(model.coef_[0] * mean / std))
    return weights, intercept


def predict(weights: np.ndarray, intercept: float, x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x @ weights + intercept, -50, 50)))


def out_of_fold(x: np.ndarray, y: np.ndarray, c_value: float, folds: int, seed: int) -> np.ndarray | None:
    from sklearn.model_selection import StratifiedKFold

    minority = int(min(np.bincount(y.astype(int), minlength=2)))
    folds = min(folds, minority)
    if folds < 2:
        return None
    probabilities = np.zeros(len(y))
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    for train, test in splitter.split(x, y):
        if len(set(y[train].tolist())) < 2:
            probabilities[test] = y[train].mean()
            continue
        weights, intercept = fit_level(x[train], y[train], c_value)
        probabilities[test] = predict(weights, intercept, x[test])
    return probabilities


def choose_threshold(probabilities: np.ndarray, labels: np.ndarray, target: float, min_support: int) -> dict:
    """Soglia piu' bassa con precisione di arresto >= target e supporto minimo."""
    best = None
    for threshold in sorted(set(np.round(probabilities, 4).tolist()) | {1.01}):
        stop = probabilities >= threshold
        if stop.sum() < min_support:
            continue
        precision = float(labels[stop].mean())
        if precision >= target:
            best = {"threshold": float(threshold), "precision": precision, "coverage": float(stop.mean())}
            break
    return best or {"threshold": 1.01, "precision": None, "coverage": 0.0, "note": "target non raggiungibile: il livello non si ferma mai"}


def calibrate(questions, features: list[str], args, name: str) -> tuple[dict, dict]:
    gate = {"name": name, "features": features, "levels": {}}
    report: dict = {}
    for level in TEXT_LEVELS:
        samples = [
            (q.levels[level].features, q.levels[level].correct)
            for q in questions
            if level in q.levels and q.levels[level].correct is not None and not q.visual_intent
        ]
        if len(samples) < args.min_samples:
            report[level] = {"skipped": f"solo {len(samples)} esempi (< {args.min_samples})"}
            continue
        x = np.array([[float(f.get(name_, 0.0)) for name_ in features] for f, _ in samples])
        y = np.array([1 if correct else 0 for _, correct in samples])
        heuristic = np.array([float(f.get("heuristic_confidence", 0.0)) for f, _ in samples])
        level_report = {"n": len(samples), "heuristic_v1": quality(heuristic, y)}
        if len(set(y.tolist())) < 2:
            level_report["skipped"] = "una sola classe: impossibile addestrare"
            report[level] = level_report
            continue
        oof = out_of_fold(x, y, args.c, args.folds, args.seed)
        if oof is not None:
            level_report[name] = quality(oof, y)
        weights, intercept = fit_level(x, y, args.c)
        fitted = predict(weights, intercept, x)
        threshold = choose_threshold(oof if oof is not None else fitted, y, args.target_precision, args.min_support)
        gate["levels"][level] = {
            "intercept": intercept,
            "weights": {feature: float(w) for feature, w in zip(features, weights)},
            "threshold": threshold["threshold"],
        }
        level_report["threshold"] = threshold
        report[level] = level_report
    return gate, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", required=True)
    parser.add_argument("--dataset", required=True, help="dataset con colonna 'split'")
    parser.add_argument("--judgments", help="default: <run>/judgments.csv se esiste")
    parser.add_argument("--split", default="validation")
    parser.add_argument("--out")
    parser.add_argument("--target-precision", type=float, default=0.85)
    parser.add_argument("--min-support", type=int, default=5)
    parser.add_argument("--min-samples", type=int, default=10)
    parser.add_argument("--c", type=float, default=0.5, help="regolarizzazione L2 (piu' basso = piu' forte)")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--visual-policy", choices=VISUAL_POLICIES, help="default: quella del motore nel manifest")
    parser.add_argument(
        "--answer-check",
        choices=["off", "refusal", "grounding"],
        help="controllo della risposta della cascata; default: quello del motore nel manifest",
    )
    parser.add_argument(
        "--refusal-max-steps",
        type=int,
        help="massimo di salite per rifiuto (0 = illimitato); default: quello del motore nel manifest",
    )
    args = parser.parse_args()

    run = Run(args.run)
    dataset = load_dataset(args.dataset)
    judgments_path = args.judgments or (Path(args.run) / "judgments.csv" if (Path(args.run) / "judgments.csv").exists() else None)
    judgments = load_judgments(judgments_path)
    if not judgments:
        print("ATTENZIONE: nessun giudizio LLM, uso il fallback token-F1 (solo per prove).")
    question_ids = split_of(dataset, args.split)
    if not question_ids:
        raise SystemExit(f"Nessuna domanda con split={args.split!r}: lancia prima split_dataset.py")
    visual_policy = args.visual_policy or (run.manifest.get("engine_status") or {}).get(
        "cascade_visual", DEFAULT_VISUAL_POLICY
    )
    answer_check_mode = answer_check_policy(args.answer_check, run.manifest)
    max_steps = answer_step_limit(args.refusal_max_steps, run.manifest)
    questions = build_questions(run, dataset, judgments, question_ids, visual_policy, answer_check_mode, max_steps)
    out = Path(args.out or Path(args.run) / "calibration")

    meta = {
        "created_at": datetime.now().astimezone().isoformat(),
        "run": str(Path(args.run).resolve()),
        "corpus_version": run.manifest.get("corpus_version"),
        "dataset_sha256": run.manifest.get("dataset_sha256"),
        "split": args.split,
        "questions": len(questions),
        "judgments": str(judgments_path) if judgments_path else "fallback_token_f1",
        "target_precision": args.target_precision,
        "visual_policy": visual_policy,
        "answer_check": answer_check_mode,
        "refusal_max_steps": max_steps,
        "c": args.c,
    }
    logistic, logistic_report = calibrate(questions, RETRIEVAL_FEATURES + QUERY_FEATURES, args, "logistic_v1")
    query_only, query_report = calibrate(questions, QUERY_FEATURES, args, "query_only_v1")
    logistic["meta"] = meta
    query_only["meta"] = meta
    write_json(out / "gate_logistic.json", logistic)
    write_json(out / "gate_query_only.json", query_only)
    write_json(out / "calibration_report.json", {"meta": meta, "logistic": logistic_report, "query_only": query_report})
    print(f"Domande di calibrazione: {len(questions)}")
    for level, data in logistic_report.items():
        heuristic = data.get("heuristic_v1", {})
        fitted = data.get("logistic_v1", {})
        print(
            f"{level:<18} n={data.get('n', 0):<4} AUROC heuristic={heuristic.get('auroc')} "
            f"logistic={fitted.get('auroc')} soglia={data.get('threshold', {}).get('threshold')} {data.get('skipped', '')}"
        )
    print(f"Scritti gate e report in {out}")


if __name__ == "__main__":
    main()
