"""Giudice LLM locale e sua validazione umana (passi 6 e 7).

Comandi:
- ``judge``: valuta ogni risposta della run con un LLM locale (Ollama) di famiglia diversa
  dal generatore. Rubrica a 5 classi: corretta, parziale, errata, rifiuto_corretto,
  rifiuto_errato. Riprende da dove si era fermato se ``judgments.csv`` esiste gia'.
- ``sample``: estrae N risposte stratificate per categoria e pipeline in ``human_review.csv``
  (senza il giudizio del modello e senza il nome della pipeline, per non influenzare).
- ``agreement``: confronta il verdetto umano con quello del giudice (kappa di Cohen con
  intervallo bootstrap, accordo grezzo, matrice di confusione).

Esempio:
    ANTHROPIC_API_KEY=... python test/eval/judge_answers.py judge --run test/results/pipelines_X --judge-model claude-opus-5-5
    python test/eval/judge_answers.py sample --run test/results/pipelines_X --n 60
    python test/eval/judge_answers.py agreement --run test/results/pipelines_X
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    CORRECT_VERDICTS,
    VERDICTS,
    Run,
    parse_bool,
    read_csv,
    write_csv,
    write_json,
)

JUDGE_PROMPT_VERSION = "judge-it-rubric-v1"
JUDGE_PROMPT = """Sei un valutatore rigoroso di risposte di un sistema di question answering su documenti.
Confronta la RISPOSTA DEL SISTEMA con la RISPOSTA ATTESA e scegli un solo verdetto.

Regole:
- Se la domanda NON ha risposta nei documenti (risposta_presente_nei_documenti = no):
  * "rifiuto_corretto" se il sistema dichiara che l'informazione non e' disponibile;
  * "errata" se il sistema fornisce comunque una risposta specifica.
- Se la domanda HA risposta nei documenti (risposta_presente_nei_documenti = si):
  * "corretta" se la risposta contiene i fatti essenziali della risposta attesa, anche con parole diverse;
  * "parziale" se contiene solo una parte dei fatti essenziali o un errore secondario;
  * "errata" se i fatti essenziali mancano o sono sbagliati o contraddetti;
  * "rifiuto_errato" se il sistema dichiara di non poter rispondere.
- Ignora i riferimenti alle fonti come [C1], lo stile e la lunghezza.
- Non usare conoscenze esterne: conta solo il confronto con la risposta attesa.

Rispondi SOLO con un oggetto JSON: {{"verdetto": "<uno tra corretta|parziale|errata|rifiuto_corretto|rifiuto_errato>", "motivazione": "<una frase>"}}

DOMANDA: {question}
risposta_presente_nei_documenti: {answerable}
RISPOSTA ATTESA: {ground_truth}
RISPOSTA DEL SISTEMA: {answer}
"""


def _parse_verdict(content: str) -> dict:
    data = json.loads(content or "{}")
    verdict = str(data.get("verdetto", "")).strip().casefold().replace(" ", "_")
    if verdict not in VERDICTS:
        raise ValueError(f"verdetto non valido: {verdict!r}")
    return {"verdict": verdict, "rationale": str(data.get("motivazione", ""))[:500]}


def ask_ollama(ollama_url: str, model: str, prompt: str, seed: int) -> dict:
    response = requests.post(
        f"{ollama_url}/api/chat",
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "format": "json",
            "stream": False,
            "options": {"temperature": 0, "seed": seed, "num_ctx": 8192},
        },
        timeout=600,
    )
    response.raise_for_status()
    outcome = _parse_verdict(response.json().get("message", {}).get("content", "{}"))
    outcome["resolved_model"] = model
    return outcome


def ask_openai(model: str, prompt: str) -> dict:
    """Giudice cloud via Responses API. La chiave arriva solo da OPENAI_API_KEY e non viene salvata."""
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        raise SystemExit("OPENAI_API_KEY non impostata: esportala nel terminale prima di lanciare il giudice.")
    response = requests.post(
        os.getenv("OPENAI_RESPONSES_URL", "https://api.openai.com/v1/responses"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "input": prompt,
            "store": False,
            "text": {"format": {"type": "json_object"}},
        },
        timeout=300,
    )
    response.raise_for_status()
    data = response.json()
    text = data.get("output_text") or "".join(
        content.get("text", "")
        for item in data.get("output", [])
        for content in item.get("content", [])
        if content.get("type") == "output_text"
    )
    outcome = _parse_verdict(text)
    usage = data.get("usage") or {}
    outcome["resolved_model"] = data.get("model", model)  # snapshot esatto, per la riproducibilita'
    outcome["input_tokens"] = int(usage.get("input_tokens", 0) or 0)
    outcome["output_tokens"] = int(usage.get("output_tokens", 0) or 0)
    return outcome


def ask_judge(args: argparse.Namespace, prompt: str) -> dict:
    if args.judge_provider == "anthropic":
        from judge_anthropic import ask_anthropic  # import lazy: serve l'SDK solo qui

        return ask_anthropic(args.judge_model, prompt, args.effort)
    if args.judge_provider == "openai":
        return ask_openai(args.judge_model, prompt)
    return ask_ollama(args.ollama_url.rstrip("/"), args.judge_model, prompt, args.seed)


def judge(args: argparse.Namespace) -> None:
    run = Run(args.run)
    generator = run.manifest.get("model", "")
    if args.judge_provider == "ollama" and args.judge_model.split(":")[0].rstrip("0123456789.") == generator.split(":")[0].rstrip("0123456789."):
        print(f"ATTENZIONE: giudice ({args.judge_model}) della stessa famiglia del generatore ({generator}).")
    out_path = Path(args.out or run.dir / "judgments.csv")
    existing = {(r["question_id"], r["pipeline"], r.get("repetition", "1")): r for r in (read_csv(out_path) if out_path.exists() else [])}
    rows = [row for row in run.rows if not row.get("error")]
    if not args.all_repetitions:
        rows = [row for row in rows if str(row.get("repetition", "1")) == "1"]
    results = list(existing.values())
    todo = [row for row in rows if (row["question_id"], row["pipeline_requested"], str(row.get("repetition", "1"))) not in existing]
    print(f"Da giudicare: {len(todo)} (gia' fatte: {len(existing)}) con {args.judge_model}")
    for index, row in enumerate(todo, start=1):
        prompt = JUDGE_PROMPT.format(
            question=row["question"],
            answerable="si" if parse_bool(row.get("answerable"), True) else "no",
            ground_truth=row.get("ground_truth") or "(nessuna: l'informazione non e' nei documenti)",
            answer=row.get("answer", ""),
        )
        try:
            outcome = ask_judge(args, prompt)
            error = ""
        except SystemExit:
            raise
        except Exception as exc:  # una risposta non valida non deve fermare tutto
            outcome, error = {"verdict": "", "rationale": ""}, str(exc)[:300]
        results.append(
            {
                "question_id": row["question_id"],
                "pipeline": row["pipeline_requested"],
                "repetition": row.get("repetition", "1"),
                "category": row.get("category", ""),
                "verdict": outcome["verdict"],
                "correct": outcome["verdict"] in CORRECT_VERDICTS if outcome["verdict"] else "",
                "rationale": outcome["rationale"],
                "judge_provider": args.judge_provider,
                "judge_model": args.judge_model,
                "judge_resolved_model": outcome.get("resolved_model", ""),
                "judge_fallback_used": outcome.get("fallback_used", ""),
                "judge_request_id": outcome.get("request_id", ""),
                "judge_input_tokens": outcome.get("input_tokens", ""),
                "judge_output_tokens": outcome.get("output_tokens", ""),
                "judge_prompt_version": JUDGE_PROMPT_VERSION,
                "error": error,
            }
        )
        if index % 20 == 0 or index == len(todo):
            write_csv(out_path, results)
            print(f"  {index}/{len(todo)}")
    write_csv(out_path, results)
    write_json(
        out_path.with_suffix(".meta.json"),
        {
            "judge_provider": args.judge_provider,
            "judge_model": args.judge_model,
            "judge_effort": args.effort if args.judge_provider == "anthropic" else None,
            "judge_resolved_models": sorted({r.get("judge_resolved_model", "") for r in results if r.get("judge_resolved_model")}),
            "judge_tokens": {
                "input": sum(int(r.get("judge_input_tokens") or 0) for r in results),
                "output": sum(int(r.get("judge_output_tokens") or 0) for r in results),
            },
            "judge_prompt_version": JUDGE_PROMPT_VERSION,
            "prompt": JUDGE_PROMPT,
            "generator_model": generator,
            "seed": args.seed,
            "created_at": datetime.now().astimezone().isoformat(),
        },
    )
    failures = sum(1 for r in results if r.get("error"))
    print(f"Scritto {out_path} ({len(results)} giudizi, {failures} falliti: rilancia per riprovarli)")
    if failures:
        kept = [r for r in results if not r.get("error")]
        write_csv(out_path, kept)


def sample(args: argparse.Namespace) -> None:
    run = Run(args.run)
    judgments = [r for r in read_csv(Path(args.run) / "judgments.csv") if r.get("verdict")]
    rows = {(r["question_id"], r["pipeline_requested"]): r for r in run.rows if str(r.get("repetition", "1")) == "1"}
    strata: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for judged in judgments:
        strata[(judged.get("category", ""), judged["pipeline"])].append(judged)
    rng = random.Random(args.seed)
    for items in strata.values():
        rng.shuffle(items)
    chosen: list[dict] = []
    keys = sorted(strata)
    while len(chosen) < args.n and any(strata[k] for k in keys):
        for key in keys:
            if strata[key] and len(chosen) < args.n:
                chosen.append(strata[key].pop())
    rng.shuffle(chosen)
    review, key_rows = [], []
    for index, judged in enumerate(chosen, start=1):
        row = rows[(judged["question_id"], judged["pipeline"])]
        item_id = f"h{index:03d}"
        review.append(
            {
                "item_id": item_id,
                "domanda": row["question"],
                "risposta_attesa": row.get("ground_truth", ""),
                "risposta_nei_documenti": "si" if parse_bool(row.get("answerable"), True) else "no",
                "risposta_sistema": row.get("answer", ""),
                "verdetto_umano": "",
                "note": "",
            }
        )
        key_rows.append({"item_id": item_id, "question_id": judged["question_id"], "pipeline": judged["pipeline"]})
    write_csv(Path(args.run) / "human_review.csv", review)
    write_csv(Path(args.run) / "human_review_key.csv", key_rows)
    print(f"Scritti human_review.csv ({len(review)} righe) e human_review_key.csv in {args.run}")
    print("Valori ammessi per 'verdetto_umano': " + ", ".join(VERDICTS))


def kappa(a: list[str], b: list[str]) -> float:
    from sklearn.metrics import cohen_kappa_score

    if len(set(a) | set(b)) < 2:
        return 1.0
    return float(cohen_kappa_score(a, b))


def agreement(args: argparse.Namespace) -> None:
    run_dir = Path(args.run)
    human = {r["item_id"]: r for r in read_csv(run_dir / "human_review.csv")}
    key = {r["item_id"]: r for r in read_csv(run_dir / "human_review_key.csv")}
    judged = {(r["question_id"], r["pipeline"]): r for r in read_csv(run_dir / "judgments.csv")}
    pairs = []
    for item_id, row in human.items():
        verdict = (row.get("verdetto_umano") or "").strip().casefold().replace(" ", "_")
        if verdict not in VERDICTS:
            continue
        mapping = key[item_id]
        model_verdict = judged.get((mapping["question_id"], mapping["pipeline"]), {}).get("verdict", "")
        if model_verdict in VERDICTS:
            pairs.append((verdict, model_verdict))
    if not pairs:
        raise SystemExit("Nessun verdetto umano valido in human_review.csv")
    human_v = [h for h, _ in pairs]
    model_v = [m for _, m in pairs]
    human_b = [h in CORRECT_VERDICTS for h in human_v]
    model_b = [m in CORRECT_VERDICTS for m in model_v]
    rng = random.Random(args.seed)
    boot = []
    for _ in range(args.bootstrap):
        idx = [rng.randrange(len(pairs)) for _ in pairs]
        boot.append(kappa([str(human_b[i]) for i in idx], [str(model_b[i]) for i in idx]))
    boot.sort()
    report = {
        "n": len(pairs),
        "raw_agreement_5class": sum(h == m for h, m in pairs) / len(pairs),
        "kappa_5class": kappa(human_v, model_v),
        "raw_agreement_binary": sum(h == m for h, m in zip(human_b, model_b)) / len(pairs),
        "kappa_binary": kappa([str(x) for x in human_b], [str(x) for x in model_b]),
        "kappa_binary_ci95": [boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot)) - 1]],
        "confusion": {f"{h} -> {m}": n for (h, m), n in sorted(Counter(pairs).items())},
        "interpretation": "kappa >= 0.6 sostanziale, >= 0.8 quasi perfetto (Landis & Koch, 1977)",
    }
    write_json(run_dir / "judge_agreement.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    j = sub.add_parser("judge")
    j.add_argument("--run", required=True)
    j.add_argument("--judge-provider", choices=["anthropic", "openai", "ollama"], default="anthropic",
                   help="anthropic (default, credenziali da ANTHROPIC_API_KEY), openai (OPENAI_API_KEY) oppure ollama locale")
    j.add_argument("--judge-model", default="claude-opus-5-5",
                   help="es. claude-opus-5-5 / claude-haiku-5-5 (anthropic), gpt-5.6-terra (openai), gemma3:12b (ollama)")
    j.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"],
                   help="solo anthropic: profondita' del ragionamento del giudice")
    j.add_argument("--ollama-url", default=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"))
    j.add_argument("--out")
    j.add_argument("--seed", type=int, default=7)
    j.add_argument("--all-repetitions", action="store_true")
    s = sub.add_parser("sample")
    s.add_argument("--run", required=True)
    s.add_argument("--n", type=int, default=60)
    s.add_argument("--seed", type=int, default=2026)
    a = sub.add_parser("agreement")
    a.add_argument("--run", required=True)
    a.add_argument("--bootstrap", type=int, default=2000)
    a.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    {"judge": judge, "sample": sample, "agreement": agreement}[args.command](args)


if __name__ == "__main__":
    main()
