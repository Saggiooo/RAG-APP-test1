"""Simulazione offline delle politiche sul TEST (passo 9).

Politiche confrontate, tutte sulle stesse domande:
- ``static:<pipeline>``: ogni pipeline sempre attiva (incluso agentic = riferimento "forte");
- ``cascade_heuristic``: cascata con la regola heuristic_v1 (soglie non calibrate);
- ``cascade_logistic``: cascata con il gate calibrato sul validation;
- ``router_query_only``: stesso procedimento ma con le sole feature della domanda;
- ``router_random``: si ferma a caso con gli stessi tassi di arresto della cascata calibrata
  (media su molte estrazioni);
- ``oracle``: livello piu' economico che risponde correttamente (limite superiore).

Produce per-question.csv (una riga per politica e domanda), summary.json e le curve
qualita'/costo al variare della soglia (curve_logistic.csv, curve_heuristic.csv).

Esempio:
    python test/eval/simulate_cascade.py --run test/results/pipelines_X \\
        --dataset test/dataset_tesi_split.csv --gate test/results/pipelines_X/calibration/gate_logistic.json
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cascade_sim import (  # noqa: E402
    DEFAULT_VISUAL_POLICY,
    VISUAL_POLICIES,
    build_questions,
    gate_decider,
    heuristic_threshold_decider,
    run_cascade,
    run_oracle,
    run_random,
    run_static,
    stop_rates,
    threshold_decider,
)
from common import (  # noqa: E402
    CHEAP_REFERENCE,
    STRONG_REFERENCE,
    TEXT_LEVELS,
    VISUAL_LEVEL,
    Run,
    SufficiencyGate,
    load_dataset,
    answer_check_policy,
    answer_step_limit,
    load_judgments,
    mean,
    percentile,
    split_of,
    write_csv,
    write_json,
)


def summarize(results: list[dict]) -> dict:
    correct = [float(r["correct"]) for r in results if r.get("correct") is not None]
    scores = [float(r["score"]) for r in results if r.get("score") is not None]
    latency = [float(r["latency"]) for r in results]
    recall = [float(r["chunk_recall"]) for r in results if r.get("chunk_recall") not in (None, "")]
    precise = [float(r["precise"]) for r in results if r.get("precise") not in (None, "")]
    faithful = [float(r["faithful"]) for r in results if r.get("faithful") not in (None, "")]
    return {
        "n": len(results),
        "accuracy": mean(correct),
        # corretta e senza affermazioni sbagliate in piu' (rubrica v2 del giudice)
        "precise_rate": mean(precise),
        # quota di risposte con affermazioni tutte supportate dall'evidenza (rifiuti puri esclusi)
        "faithful_rate": mean(faithful),
        "mean_score": mean(scores),
        "latency_mean": mean(latency),
        "latency_p50": percentile(latency, 0.5),
        "latency_p95": percentile(latency, 0.95),
        "tokens_mean": mean([float(r["tokens"]) for r in results]),
        "llm_calls_mean": mean([float(r["llm_calls"]) for r in results]),
        "cloud_images_mean": mean([float(r["cloud_images"]) for r in results]),
        "cloud_cost_usd_mean": mean([float(r.get("cloud_cost_usd") or 0.0) for r in results]),
        # Quante domande sono arrivate al livello visuale e con quale stima (vedi cascade_sim).
        "visual_estimates": dict(Counter(r.get("visual_estimate") for r in results if r.get("visual_estimate"))),
        "escalation_rate": mean([1.0 if int(r["escalations"]) > 0 else 0.0 for r in results]),
        "chunk_recall_mean": mean(recall),
        "stop_levels": dict(Counter(r["stop_level"] for r in results)),
    }


def curve(questions, run, make_decider, thresholds) -> list[dict]:
    points = []
    for threshold in thresholds:
        decide = make_decider(threshold)
        results = [run_cascade(run, q, decide) for q in questions]
        summary = summarize(results)
        points.append({"threshold": round(threshold, 4), **{k: v for k, v in summary.items() if k != "stop_levels"}})
    return points


def pgr_metrics(points: list[dict], cheap: dict, strong: dict) -> dict:
    """Metriche alla RouteLLM: PGR, APGR e CPT, con costo = latenza media."""
    gap = (strong.get("accuracy") or 0) - (cheap.get("accuracy") or 0)
    strong_cost = strong.get("latency_mean") or 0
    if gap <= 0 or strong_cost <= 0:
        return {"note": "PGR non definito: la pipeline forte non supera quella economica su questo test"}
    enriched = [
        {
            **p,
            "pgr": ((p["accuracy"] or 0) - (cheap["accuracy"] or 0)) / gap,
            "cost_fraction": (p["latency_mean"] or 0) / strong_cost,
        }
        for p in points
    ]
    def best_pgr(max_cost: float) -> float:
        values = [p["pgr"] for p in enriched if p["cost_fraction"] <= max_cost]
        return max(values) if values else 0.0
    grid = [i / 10 for i in range(1, 11)]
    apgr = sum(best_pgr(c) for c in grid) / len(grid)
    def cpt(target: float) -> float | None:
        costs = [p["cost_fraction"] for p in enriched if p["pgr"] >= target]
        return min(costs) if costs else None
    return {"apgr": apgr, "cpt_50": cpt(0.5), "cpt_80": cpt(0.8), "points": enriched}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--judgments")
    parser.add_argument("--split", default="test", help="'' per usare tutte le domande")
    parser.add_argument("--gate", help="gate_logistic.json (da calibrate_gate.py)")
    parser.add_argument("--query-gate", help="gate_query_only.json")
    parser.add_argument("--out")
    parser.add_argument(
        "--visual-policy",
        choices=VISUAL_POLICIES,
        help="default: CASCADE_VISUAL registrato nel manifest della run, altrimenti intent_or_failure (default del motore)",
    )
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
    parser.add_argument("--random-draws", type=int, default=500)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    run = Run(args.run)
    dataset = load_dataset(args.dataset)
    judgments_path = args.judgments or (Path(args.run) / "judgments.csv" if (Path(args.run) / "judgments.csv").exists() else None)
    judgments = load_judgments(judgments_path)
    if not judgments:
        print("ATTENZIONE: nessun giudizio LLM, uso il fallback token-F1 (solo per prove).")
    visual_policy = args.visual_policy or (run.manifest.get("engine_status") or {}).get(
        "cascade_visual", DEFAULT_VISUAL_POLICY
    )
    answer_check_mode = answer_check_policy(args.answer_check, run.manifest)
    max_steps = answer_step_limit(args.refusal_max_steps, run.manifest)
    questions = build_questions(run, dataset, judgments, split_of(dataset, args.split), visual_policy, answer_check_mode, max_steps)
    if not questions:
        raise SystemExit("Nessuna domanda da simulare (controlla --split e la run)")
    out = Path(args.out or Path(args.run) / f"simulation_{args.split or 'all'}")
    gate_path = Path(args.gate) if args.gate else Path(args.run) / "calibration" / "gate_logistic.json"
    query_path = Path(args.query_gate) if args.query_gate else Path(args.run) / "calibration" / "gate_query_only.json"
    logistic = json.loads(gate_path.read_text(encoding="utf-8")) if gate_path.exists() else None
    query_only = json.loads(query_path.read_text(encoding="utf-8")) if query_path.exists() else None

    per_question: list[dict] = []
    summaries: dict[str, dict] = {}

    def record(policy: str, results: list[dict]) -> None:
        for result in results:
            per_question.append({"policy": policy, **result})
        summaries[policy] = summarize(results)

    for pipeline in TEXT_LEVELS + [VISUAL_LEVEL]:
        results = [r for r in (run_static(run, q, pipeline) for q in questions) if r]
        if results:
            record(f"static:{pipeline}", results)
    record("cascade_heuristic", [run_cascade(run, q, gate_decider(SufficiencyGate())) for q in questions])
    calibrated_results = None
    if logistic:
        calibrated_results = [run_cascade(run, q, gate_decider(SufficiencyGate(logistic))) for q in questions]
        record("cascade_logistic", calibrated_results)
    if query_only:
        record("router_query_only", [run_cascade(run, q, gate_decider(SufficiencyGate(query_only))) for q in questions])
    reference = calibrated_results or [r for r in per_question if r["policy"] == "cascade_heuristic"]
    rates = stop_rates(reference)
    rng = random.Random(args.seed)
    draws = [[run_random(run, q, rates, rng) for q in questions] for _ in range(args.random_draws)]
    averaged = []
    for index, question in enumerate(questions):
        samples = [draw[index] for draw in draws]
        base = dict(samples[0])
        for key in ("latency", "tokens", "llm_calls", "cloud_images", "escalations"):
            base[key] = mean([float(s[key]) for s in samples])
        for key in ("correct", "score", "precise", "faithful"):
            values = [float(s[key]) for s in samples if s.get(key) is not None]
            base[key] = mean(values)
        base["stop_level"] = Counter(s["stop_level"] for s in samples).most_common(1)[0][0]
        averaged.append(base)
    record("router_random", averaged)
    record("oracle", [run_oracle(run, q) for q in questions])

    thresholds = [i / 40 for i in range(0, 41)]
    curves = {"heuristic": curve(questions, run, heuristic_threshold_decider, thresholds)}
    if logistic:
        curves["logistic"] = curve(questions, run, lambda t: threshold_decider(logistic, t), thresholds)
    cheap = summaries.get(f"static:{CHEAP_REFERENCE}", {})
    strong = summaries.get(f"static:{STRONG_REFERENCE}", {})
    routing = {name: pgr_metrics(points, cheap, strong) for name, points in curves.items()}

    per_category: dict[str, dict] = defaultdict(dict)
    for policy in summaries:
        by_cat: dict[str, list] = defaultdict(list)
        for row in per_question:
            if row["policy"] == policy:
                by_cat[row["category"]].append(row)
        for category, rows in by_cat.items():
            per_category[category][policy] = {k: v for k, v in summarize(rows).items() if k in ("n", "accuracy", "latency_mean", "escalation_rate")}

    # Documenti scritti per la tesi contro documenti reali (domanda di Simone, 09/12).
    per_origin: dict[str, dict] = defaultdict(dict)
    for policy in summaries:
        by_origin: dict[str, list] = defaultdict(list)
        for row in per_question:
            if row["policy"] == policy:
                by_origin[row.get("origin") or ""].append(row)
        for origin, rows in by_origin.items():
            per_origin[origin][policy] = {
                k: v for k, v in summarize(rows).items() if k in ("n", "accuracy", "precise_rate", "faithful_rate", "latency_mean")
            }

    write_csv(out / "per_question.csv", per_question)
    for name, points in curves.items():
        write_csv(out / f"curve_{name}.csv", points)
    write_json(
        out / "summary.json",
        {
            "meta": {
                "created_at": datetime.now().astimezone().isoformat(),
                "run": str(Path(args.run).resolve()),
                "split": args.split,
                "questions": len(questions),
                "judgments": str(judgments_path) if judgments_path else "fallback_token_f1",
                "gate": str(gate_path) if logistic else None,
                "query_gate": str(query_path) if query_only else None,
                "visual_policy": visual_policy,
        "answer_check": answer_check_mode,
        "refusal_max_steps": max_steps,
                "random_stop_rates": rates,
            },
            "policies": summaries,
            "routing_metrics": {k: {kk: vv for kk, vv in v.items() if kk != "points"} for k, v in routing.items()},
            "per_category": per_category,
            "per_origin": per_origin,
        },
    )
    print(f"Domande simulate: {len(questions)}  ->  {out}")
    print(f"{'politica':<32}{'accuratezza':>12}{'latenza media':>15}{'token':>10}{'escalation':>12}")
    for policy, s in summaries.items():
        acc = "-" if s["accuracy"] is None else f"{s['accuracy']:.3f}"
        print(f"{policy:<32}{acc:>12}{s['latency_mean']:>15.2f}{s['tokens_mean']:>10.0f}{s['escalation_rate']:>12.2f}")


if __name__ == "__main__":
    main()
