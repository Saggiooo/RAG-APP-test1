"""Statistica, tabelle e grafici per il Capitolo 5 (passo 10).

Legge l'output di ``simulate_cascade.py`` (e la run per le metriche di retrieval) e scrive:
- ``report.md``: tabelle pronte per la tesi (retrieval, politiche con IC95% bootstrap,
  confronti appaiati con McNemar/Wilcoxon e correzione di Holm, categorie, metriche RouteLLM);
- ``quality_cost.svg``: accuratezza vs latenza media, con le curve al variare della soglia;
- ``stats.json``: tutti i numeri in forma leggibile da programma.

Esempio:
    python test/eval/analyze_results.py --run test/results/pipelines_X \\
        --sim test/results/pipelines_X/simulation_test --dataset test/dataset_tesi_split.csv
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Run, load_dataset, mean, read_csv, split_of, to_float, write_json  # noqa: E402

MAIN = "cascade_logistic"
COMPARISONS = [
    ("cascade_logistic", "static:agentic_iterative", "cascata calibrata vs agente sempre attivo"),
    ("cascade_logistic", "static:hybrid_reranked", "cascata calibrata vs reranker sempre attivo"),
    ("cascade_logistic", "cascade_heuristic", "gate calibrato vs gate euristico"),
    ("cascade_logistic", "router_query_only", "evidenza vs sola domanda"),
    ("cascade_logistic", "static:hybrid_rrf", "cascata calibrata vs livello piu' economico"),
]


def as_number(value) -> float:
    """per_question.csv salva la correttezza come "True"/"False" (statiche, cascate) o come
    media (router casuale): to_float da solo trasformava "True" in 0 e azzerava l'IC."""
    text = str(value).strip()
    if text == "True":
        return 1.0
    if text == "False":
        return 0.0
    return to_float(value)


def bootstrap_ci(values: list[float], draws: int, rng: random.Random) -> tuple[float, float] | None:
    if not values:
        return None
    means = sorted(mean([values[rng.randrange(len(values))] for _ in values]) for _ in range(draws))
    return means[int(0.025 * draws)], means[int(0.975 * draws) - 1]


def holm(pvalues: list[float | None]) -> list[float | None]:
    indexed = sorted([(p, i) for i, p in enumerate(pvalues) if p is not None])
    adjusted: list[float | None] = [None] * len(pvalues)
    running = 0.0
    m = len(indexed)
    for rank, (p, i) in enumerate(indexed):
        running = max(running, min(1.0, (m - rank) * p))
        adjusted[i] = running
    return adjusted


def mcnemar(a: list[bool], b: list[bool]) -> dict:
    from scipy.stats import binomtest

    only_a = sum(1 for x, y in zip(a, b) if x and not y)
    only_b = sum(1 for x, y in zip(a, b) if y and not x)
    n = only_a + only_b
    p = float(binomtest(only_a, n, 0.5).pvalue) if n else 1.0
    return {"solo_A_corretta": only_a, "solo_B_corretta": only_b, "p": p}


def wilcoxon(a: list[float], b: list[float]) -> float | None:
    from scipy.stats import wilcoxon as test

    diffs = [x - y for x, y in zip(a, b)]
    if len(diffs) < 6 or all(abs(d) < 1e-12 for d in diffs):
        return None
    return float(test(a, b).pvalue)


def fmt(value, digits=3, pct=False) -> str:
    if value is None:
        return "–"
    return f"{value * 100:.1f}%" if pct else f"{value:.{digits}f}"


def svg_plot(policies: dict, curves: dict[str, list[dict]], path: Path) -> None:
    width, height, pad = 760, 480, 60
    points = [(s["latency_mean"], s["accuracy"]) for s in policies.values() if s.get("accuracy") is not None]
    for curve in curves.values():
        points += [(to_float(p["latency_mean"]), to_float(p["accuracy"])) for p in curve]
    if not points:
        return
    max_x = max(x for x, _ in points) * 1.1 or 1.0
    def sx(x): return pad + (width - 2 * pad) * x / max_x
    def sy(y): return height - pad - (height - 2 * pad) * y
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="Helvetica" font-size="11">',
        f'<rect width="{width}" height="{height}" fill="white"/>',
        f'<line x1="{pad}" y1="{height-pad}" x2="{width-pad}" y2="{height-pad}" stroke="#333"/>',
        f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{height-pad}" stroke="#333"/>',
        f'<text x="{width/2}" y="{height-18}" text-anchor="middle">Latenza media per domanda (s)</text>',
        f'<text x="18" y="{height/2}" transform="rotate(-90 18 {height/2})" text-anchor="middle">Accuratezza</text>',
    ]
    for i in range(0, 11, 2):
        y = i / 10
        parts.append(f'<text x="{pad-8}" y="{sy(y)+4}" text-anchor="end">{y:.1f}</text>')
        parts.append(f'<line x1="{pad}" y1="{sy(y)}" x2="{width-pad}" y2="{sy(y)}" stroke="#eee"/>')
    for i in range(0, 6):
        x = max_x * i / 5
        parts.append(f'<text x="{sx(x)}" y="{height-pad+16}" text-anchor="middle">{x:.1f}</text>')
    colors = {"logistic": "#2f6fd6", "heuristic": "#e0a800"}
    for name, curve in curves.items():
        coords = " ".join(f"{sx(to_float(p['latency_mean'])):.1f},{sy(to_float(p['accuracy'])):.1f}" for p in curve)
        parts.append(f'<polyline points="{coords}" fill="none" stroke="{colors.get(name, "#888")}" stroke-width="1.5" stroke-dasharray="4 3"/>')
    for name, s in policies.items():
        if s.get("accuracy") is None:
            continue
        color = "#2f6fd6" if name == MAIN else ("#c0392b" if name == "oracle" else "#444")
        x, y = sx(s["latency_mean"]), sy(s["accuracy"])
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{color}"/>')
        parts.append(f'<text x="{x+7:.1f}" y="{y-6:.1f}" fill="{color}">{name.replace("static:", "")}</text>')
    parts.append(f'<text x="{width-pad}" y="{pad-20}" text-anchor="end" fill="#2f6fd6">--- curva gate calibrato</text>')
    parts.append(f'<text x="{width-pad}" y="{pad-6}" text-anchor="end" fill="#e0a800">--- curva gate euristico</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", required=True)
    parser.add_argument("--sim", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--bootstrap", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    rng = random.Random(args.seed)
    sim = Path(args.sim)
    summary = json.loads((sim / "summary.json").read_text(encoding="utf-8"))
    rows = read_csv(sim / "per_question.csv")
    by_policy: dict[str, dict[str, dict]] = defaultdict(dict)
    for row in rows:
        by_policy[row["policy"]][row["question_id"]] = row
    curves = {p.stem.replace("curve_", ""): read_csv(p) for p in sim.glob("curve_*.csv")}

    # --- retrieval delle pipeline statiche (sulle domande dello stesso split)
    run = Run(args.run)
    dataset = load_dataset(args.dataset)
    split_ids = split_of(dataset, summary["meta"].get("split") or None)
    retrieval: dict[str, dict] = {}
    for pipeline in run.pipelines:
        selected = [run.row(q, pipeline) for q in run.question_ids if q in split_ids]
        selected = [r for r in selected if r]
        retrieval[pipeline] = {
            metric: mean([to_float(r[metric]) for r in selected if r.get(metric) not in (None, "")])
            for metric in ("chunk_recall", "chunk_ndcg", "source_recall", "page_recall")
        }

    # --- politiche con IC bootstrap
    policy_stats: dict[str, dict] = {}
    for policy, items in by_policy.items():
        correct = [as_number(r["correct"]) for r in items.values() if r.get("correct") not in (None, "")]
        latency = [to_float(r["latency"]) for r in items.values()]
        tokens = [to_float(r["tokens"]) for r in items.values()]
        policy_stats[policy] = {
            **summary["policies"].get(policy, {}),
            "accuracy_ci95": bootstrap_ci(correct, args.bootstrap, rng),
            "latency_ci95": bootstrap_ci(latency, args.bootstrap, rng),
            "tokens_ci95": bootstrap_ci(tokens, args.bootstrap, rng),
        }

    # --- confronti appaiati
    comparisons = []
    for a, b, label in COMPARISONS:
        if a not in by_policy or b not in by_policy:
            continue
        common_ids = sorted(set(by_policy[a]) & set(by_policy[b]))
        ra = [by_policy[a][q] for q in common_ids]
        rb = [by_policy[b][q] for q in common_ids]
        paired = [(x, y) for x, y in zip(ra, rb) if x.get("correct") not in (None, "") and y.get("correct") not in (None, "")]
        acc_a = [as_number(x["correct"]) >= 0.5 for x, _ in paired]
        acc_b = [as_number(y["correct"]) >= 0.5 for _, y in paired]
        lat_a = [to_float(x["latency"]) for x in ra]
        lat_b = [to_float(y["latency"]) for y in rb]
        diffs = [float(x) - float(y) for x, y in zip(acc_a, acc_b)]
        comparisons.append(
            {
                "confronto": label,
                "A": a,
                "B": b,
                "n": len(paired),
                "delta_accuratezza": mean(diffs),
                "delta_accuratezza_ci95": bootstrap_ci(diffs, args.bootstrap, rng),
                "mcnemar": mcnemar(acc_a, acc_b),
                "rapporto_latenza": (mean(lat_a) / mean(lat_b)) if mean(lat_b) else None,
                "wilcoxon_latenza_p": wilcoxon(lat_a, lat_b),
            }
        )
    adjusted = holm([c["mcnemar"]["p"] for c in comparisons] + [c["wilcoxon_latenza_p"] for c in comparisons])
    for index, comparison in enumerate(comparisons):
        comparison["mcnemar"]["p_holm"] = adjusted[index]
        comparison["wilcoxon_latenza_p_holm"] = adjusted[len(comparisons) + index]

    write_json(sim / "stats.json", {"retrieval": retrieval, "policies": policy_stats, "comparisons": comparisons, "routing": summary.get("routing_metrics")})
    svg_plot({k: v for k, v in policy_stats.items()}, curves, sim / "quality_cost.svg")

    # --- report markdown
    lines = [
        "# Risultati sperimentali",
        "",
        f"Split: **{summary['meta'].get('split') or 'tutte'}** · domande: **{summary['meta']['questions']}** · "
        f"giudizi: `{Path(str(summary['meta']['judgments'])).name}` · politica visuale: `{summary['meta']['visual_policy']}`",
        "",
        "## Retrieval delle pipeline statiche",
        "",
        "| Pipeline | Recall@k chunk | nDCG chunk | Recall fonte | Recall pagina |",
        "|---|---:|---:|---:|---:|",
    ]
    for pipeline, values in retrieval.items():
        lines.append(f"| {pipeline} | {fmt(values['chunk_recall'])} | {fmt(values['chunk_ndcg'])} | {fmt(values['source_recall'])} | {fmt(values['page_recall'])} |")
    lines += [
        "",
        "## Qualità e costo delle politiche",
        "",
        "| Politica | Accuratezza [IC95%] | Precisa | Fedele | Latenza media s [IC95%] | p95 s | Token | Chiamate LLM | Immagini cloud | Costo cloud $ | Escalation |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for policy, s in policy_stats.items():
        acc_ci = s.get("accuracy_ci95") or (None, None)
        lat_ci = s.get("latency_ci95") or (None, None)
        lines.append(
            f"| {policy} | {fmt(s.get('accuracy'), pct=True)} [{fmt(acc_ci[0], pct=True)}, {fmt(acc_ci[1], pct=True)}] "
            f"| {fmt(s.get('precise_rate'), pct=True)} | {fmt(s.get('faithful_rate'), pct=True)} "
            f"| {fmt(s.get('latency_mean'), 2)} [{fmt(lat_ci[0], 2)}, {fmt(lat_ci[1], 2)}] | {fmt(s.get('latency_p95'), 2)} "
            f"| {fmt(s.get('tokens_mean'), 0)} | {fmt(s.get('llm_calls_mean'), 2)} | {fmt(s.get('cloud_images_mean'), 2)} "
            f"| {fmt(s.get('cloud_cost_usd_mean'), 5)} | {fmt(s.get('escalation_rate'), pct=True)} |"
        )
    lines += [
        "",
        "Precisa = corretta e senza affermazioni sbagliate in piu'; Fedele = tutte le affermazioni "
        "supportate dall'evidenza passata al generatore (rifiuti puri esclusi). Entrambe dal giudice, rubrica v2.",
        "",
        "## Confronti appaiati (stesse domande)",
        "",
        "McNemar esatto sulla correttezza, Wilcoxon sulla latenza; p corretti con Holm su tutti i test.",
        "",
        "| Confronto | n | Δ accuratezza [IC95%] | p McNemar (Holm) | Latenza A/B | p Wilcoxon (Holm) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for c in comparisons:
        ci = c["delta_accuratezza_ci95"] or (None, None)
        lines.append(
            f"| {c['confronto']} | {c['n']} | {fmt(c['delta_accuratezza'], pct=True)} [{fmt(ci[0], pct=True)}, {fmt(ci[1], pct=True)}] "
            f"| {fmt(c['mcnemar']['p_holm'], 4)} | {fmt(c['rapporto_latenza'], 2)} | {fmt(c['wilcoxon_latenza_p_holm'], 4)} |"
        )
    lines += ["", "## Metriche di routing (stile RouteLLM, costo = latenza)", ""]
    for name, metrics in (summary.get("routing_metrics") or {}).items():
        lines.append(f"- **{name}**: APGR={fmt(metrics.get('apgr'))}, CPT(50%)={fmt(metrics.get('cpt_50'))}, CPT(80%)={fmt(metrics.get('cpt_80'))} {metrics.get('note', '')}")
    lines += ["", "## Accuratezza per categoria", ""]
    categories = summary.get("per_category", {})
    policies = [p for p in ("static:hybrid_rrf", "static:hybrid_reranked", "static:agentic_iterative", "static:selective_multimodal", "cascade_heuristic", "cascade_logistic", "oracle") if p in policy_stats]
    lines.append("| Categoria | " + " | ".join(p.replace("static:", "") for p in policies) + " |")
    lines.append("|---|" + "---:|" * len(policies))
    for category, values in sorted(categories.items()):
        cells = [fmt((values.get(p) or {}).get("accuracy"), pct=True) for p in policies]
        lines.append(f"| {category} | " + " | ".join(cells) + " |")
    lines += ["", "## Accuratezza per origine dei documenti", "",
              "`sintetici` = documenti scritti per la tesi; `esterni` = documenti pubblici reali.", ""]
    lines.append("| Origine | n | " + " | ".join(p.replace("static:", "") for p in policies) + " |")
    lines.append("|---|---:|" + "---:|" * len(policies))
    for origin, values in sorted((summary.get("per_origin") or {}).items()):
        n = next((v.get("n") for v in values.values() if v.get("n")), 0)
        cells = [fmt((values.get(p) or {}).get("accuracy"), pct=True) for p in policies]
        lines.append(f"| {origin} | {n} | " + " | ".join(cells) + " |")
    lines += ["", "![Qualità vs costo](quality_cost.svg)", ""]
    (sim / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Scritti {sim / 'report.md'}, {sim / 'quality_cost.svg'}, {sim / 'stats.json'}")


if __name__ == "__main__":
    main()
