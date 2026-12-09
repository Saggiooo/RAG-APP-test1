"""Giudice LLM locale e sua validazione umana (passi 6 e 7).

Comandi:
- ``judge``: valuta ogni risposta della run (default Claude Opus 5.5; anche OpenAI o Ollama).
  Rubrica ``judge-it-rubric-v2``, tre giudizi separati: correttezza rispetto alla risposta
  attesa (corretta, parziale, errata, rifiuto_corretto, rifiuto_errato), errori aggiuntivi
  (affermazioni sbagliate oltre alla risposta attesa) e fedelta' all'evidenza passata al
  generatore (supportata, parzialmente_supportata, non_supportata, non_applicabile).
  Riprende da dove si era fermato se ``judgments.csv`` esiste gia' (stessa rubrica).
- ``sample``: estrae N risposte stratificate per categoria e pipeline in ``human_review.csv``
  (senza i giudizi del modello e senza il nome della pipeline, per non influenzare) e
  l'evidenza di ogni risposta in ``human_review_evidenza.md``.
- ``agreement``: confronta i tre giudizi umani con quelli del giudice (kappa di Cohen con
  intervallo bootstrap, accordo grezzo, matrice di confusione).

- ``batch-submit`` / ``batch-collect``: come ``judge`` ma con il Message Batches API
  (default Claude Sonnet 5.5, effort medium, -50 % sul costo dei token).

Esempio:
    python test/eval/judge_answers.py batch-submit --run test/results/pipelines_X
    python test/eval/judge_answers.py batch-collect --run test/results/pipelines_X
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

JUDGE_PROMPT_VERSION = "judge-it-rubric-v2"
FAITHFULNESS = ("supportata", "parzialmente_supportata", "non_supportata", "non_applicabile")
EVIDENCE_CHARS_PER_ITEM = 2500
EVIDENCE_CHARS_TOTAL = 24000

JUDGE_PROMPT = """Sei un valutatore rigoroso di risposte di un sistema di question answering su documenti (RAG).
Valuti TRE aspetti separati della RISPOSTA DEL SISTEMA.

1) "verdetto" - correttezza rispetto alla RISPOSTA ATTESA (un solo valore):
- Se la domanda NON ha risposta nei documenti (risposta_presente_nei_documenti = no):
  * "rifiuto_corretto" se il sistema dichiara che l'informazione non e' disponibile;
  * "errata" se il sistema fornisce comunque una risposta specifica.
- Se la domanda HA risposta nei documenti (risposta_presente_nei_documenti = si):
  * "corretta" se contiene tutti i fatti essenziali della risposta attesa, anche con parole
    diverse o forme equivalenti (es. "sessantasei centodecimi" = 66/110); numeri e unita' devono coincidere;
  * "parziale" se contiene solo una parte dei fatti essenziali (es. in un confronto ne manca uno),
    oppure se afferma un fatto essenziale e poi lo nega o lo mette in dubbio;
  * "errata" se i fatti essenziali mancano, sono sbagliati o contraddetti;
  * "rifiuto_errato" se il sistema dichiara di non poter rispondere.
- Qui conta solo il confronto con i fatti della risposta attesa: le affermazioni in piu' si valutano al punto 2.

2) "errori_aggiuntivi" (true/false): true se la risposta contiene almeno un'affermazione, oltre ai
fatti della risposta attesa, che e' sbagliata rispetto alla risposta attesa o all'EVIDENZA, oppure che
contraddice un'altra parte della risposta (es. una condizione o un'eccezione inventata, un passaggio
di calcolo sbagliato, un dato riferito all'anno sbagliato). I dettagli in piu' corretti NON sono errori.

3) "fedelta" - rispetto all'EVIDENZA fornita al sistema (non alla risposta attesa):
  * "supportata" se ogni affermazione fattuale della risposta e' scritta nell'evidenza o ne segue con un calcolo diretto;
  * "parzialmente_supportata" se il contenuto principale e' nell'evidenza ma almeno un'affermazione non lo e',
    oppure l'evidenza e' riportata alterandone il senso (es. una regola valida solo in un caso presentata come generale);
  * "non_supportata" se il contenuto principale della risposta non e' nell'evidenza;
  * "non_applicabile" se la risposta e' solo un rifiuto, senza affermazioni sul contenuto dei documenti
    (se il rifiuto descrive cosa contiene l'evidenza, valuta quelle affermazioni).
  Una risposta puo' essere fedele ma sbagliata (evidenza sbagliata o incompleta) o corretta ma non fedele.
  Le parti "Analisi VLM" sono descrizioni di immagini fatte da un altro modello: trattale come evidenza.

Ignora i riferimenti alle fonti come [C1], lo stile e la lunghezza. Non usare conoscenze esterne.

Rispondi SOLO con un oggetto JSON:
{{"verdetto": "<corretta|parziale|errata|rifiuto_corretto|rifiuto_errato>", "errori_aggiuntivi": <true|false>, "fedelta": "<supportata|parzialmente_supportata|non_supportata|non_applicabile>", "motivazione": "<una o due frasi>"}}

DOMANDA: {question}
risposta_presente_nei_documenti: {answerable}
RISPOSTA ATTESA: {ground_truth}

EVIDENZA FORNITA AL SISTEMA:
{evidence}

RISPOSTA DEL SISTEMA: {answer}
"""


def format_evidence(citations: list[dict]) -> str:
    """Evidenza passata al generatore, con etichette [C1]... come nel prompt di risposta."""
    if not citations:
        return "(nessuna evidenza recuperata)"
    blocks, used = [], 0
    for index, item in enumerate(citations, start=1):
        label = item.get("citation_id") or f"C{index}"
        source = Path(str(item.get("source", ""))).name
        text = str(item.get("text", "")).strip()
        if len(text) > EVIDENCE_CHARS_PER_ITEM:
            text = text[:EVIDENCE_CHARS_PER_ITEM] + " [...]"
        block = f"[{label}] {source}, p. {item.get('page')}, {item.get('modality', 'text')}\n{text}"
        if used + len(block) > EVIDENCE_CHARS_TOTAL:
            blocks.append(f"[... altre {len(citations) - index + 1} evidenze omesse per lunghezza]")
            break
        blocks.append(block)
        used += len(block)
    return "\n\n".join(blocks)


def _parse_verdict(content: str) -> dict:
    data = json.loads(content or "{}")
    verdict = str(data.get("verdetto", "")).strip().casefold().replace(" ", "_")
    if verdict not in VERDICTS:
        raise ValueError(f"verdetto non valido: {verdict!r}")
    extra = data.get("errori_aggiuntivi")
    if isinstance(extra, str):
        extra = parse_bool(extra, None)
    if not isinstance(extra, bool):
        raise ValueError(f"errori_aggiuntivi non valido: {data.get('errori_aggiuntivi')!r}")
    faithfulness = str(data.get("fedelta", "")).strip().casefold().replace(" ", "_")
    if faithfulness not in FAITHFULNESS:
        raise ValueError(f"fedelta non valida: {faithfulness!r}")
    return {
        "verdict": verdict,
        "extra_errors": extra,
        "faithfulness": faithfulness,
        "rationale": str(data.get("motivazione", ""))[:800],
    }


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


def build_prompt(run: Run, row: dict) -> str:
    return JUDGE_PROMPT.format(
        question=row["question"],
        answerable="si" if parse_bool(row.get("answerable"), True) else "no",
        ground_truth=row.get("ground_truth") or "(nessuna: l'informazione non e' nei documenti)",
        evidence=format_evidence(run.trace(row).get("citations", [])),
        answer=row.get("answer", ""),
    )


def _row_key(row: dict) -> tuple[str, str, str]:
    return (row["question_id"], row.get("pipeline_requested") or row["pipeline"], str(row.get("repetition", "1")))


def _pending(args: argparse.Namespace, run: Run, out_path: Path) -> tuple[list[dict], list[dict]]:
    """Giudizi gia' scritti (stessa rubrica) e risposte ancora da giudicare."""
    previous = read_csv(out_path) if out_path.exists() else []
    versions = {r.get("judge_prompt_version", "") for r in previous}
    if previous and versions != {JUDGE_PROMPT_VERSION}:
        raise SystemExit(
            f"{out_path} contiene giudizi di un'altra rubrica ({', '.join(sorted(versions))}): "
            "usa --out per scrivere in un file nuovo, non si mescolano versioni."
        )
    existing = {(r["question_id"], r["pipeline"], str(r.get("repetition", "1"))): r for r in previous}
    rows = [row for row in run.rows if not row.get("error")]
    if not args.all_repetitions:
        rows = [row for row in rows if str(row.get("repetition", "1")) == "1"]
    todo = [row for row in rows if _row_key(row) not in existing]
    return list(existing.values()), todo


def judgment_row(row: dict, outcome: dict, error: str, provider: str, model: str) -> dict:
    verdict = outcome.get("verdict", "")
    faithfulness = outcome.get("faithfulness", "")
    return {
        "question_id": row["question_id"],
        "pipeline": row["pipeline_requested"],
        "repetition": row.get("repetition", "1"),
        "category": row.get("category", ""),
        "verdict": verdict,
        "correct": verdict in CORRECT_VERDICTS if verdict else "",
        "extra_errors": outcome.get("extra_errors", ""),
        # "precisa" = corretta e senza affermazioni sbagliate in piu'
        "precise": (verdict in CORRECT_VERDICTS and outcome.get("extra_errors") is False) if verdict else "",
        "faithfulness": faithfulness,
        "faithful": {"supportata": True, "parzialmente_supportata": False, "non_supportata": False}.get(faithfulness, ""),
        "rationale": outcome.get("rationale", ""),
        "judge_provider": provider,
        "judge_model": model,
        "judge_resolved_model": outcome.get("resolved_model", ""),
        "judge_fallback_used": outcome.get("fallback_used", ""),
        "judge_request_id": outcome.get("request_id", ""),
        "judge_input_tokens": outcome.get("input_tokens", ""),
        "judge_output_tokens": outcome.get("output_tokens", ""),
        "judge_prompt_version": JUDGE_PROMPT_VERSION,
        "error": error,
    }


def write_judgments(out_path: Path, results: list[dict], run: Run, meta: dict) -> None:
    """Scrive giudizi e metadati; le righe in errore non restano nel CSV (si riprovano)."""
    kept = [r for r in results if not r.get("error")]
    write_csv(out_path, kept)
    meta_path = out_path.with_suffix(".meta.json")
    previous = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    batch_ids = list(dict.fromkeys((previous.get("batch_ids") or []) + (meta.pop("batch_ids", []) or [])))
    write_json(
        meta_path,
        {
            **meta,
            "batch_ids": batch_ids,
            "judge_resolved_models": sorted({r.get("judge_resolved_model", "") for r in kept if r.get("judge_resolved_model")}),
            "judge_tokens": {
                "input": sum(int(r.get("judge_input_tokens") or 0) for r in kept),
                "output": sum(int(r.get("judge_output_tokens") or 0) for r in kept),
            },
            "judge_prompt_version": JUDGE_PROMPT_VERSION,
            "prompt": JUDGE_PROMPT,
            "evidence_chars_per_item": EVIDENCE_CHARS_PER_ITEM,
            "evidence_chars_total": EVIDENCE_CHARS_TOTAL,
            "generator_model": run.manifest.get("model", ""),
            "generator_results_class": run.manifest.get("results_class", ""),
            "created_at": datetime.now().astimezone().isoformat(),
        },
    )
    failures = len(results) - len(kept)
    print(f"Scritto {out_path} ({len(kept)} giudizi; {failures} non riusciti: rilancia per riprovarli)")


def judge(args: argparse.Namespace) -> None:
    run = Run(args.run)
    generator = run.manifest.get("model", "")
    if args.judge_provider == "ollama" and args.judge_model.split(":")[0].rstrip("0123456789.") == generator.split(":")[0].rstrip("0123456789."):
        print(f"ATTENZIONE: giudice ({args.judge_model}) della stessa famiglia del generatore ({generator}).")
    out_path = Path(args.out or run.dir / "judgments.csv")
    results, todo = _pending(args, run, out_path)
    print(f"Da giudicare: {len(todo)} (gia' fatte: {len(results)}) con {args.judge_model}")
    for index, row in enumerate(todo, start=1):
        try:
            outcome, error = ask_judge(args, build_prompt(run, row)), ""
        except SystemExit:
            raise
        except Exception as exc:  # una risposta non valida non deve fermare tutto
            outcome, error = {}, str(exc)[:300]
        results.append(judgment_row(row, outcome, error, args.judge_provider, args.judge_model))
        if index % 20 == 0 or index == len(todo):
            write_csv(out_path, results)
            print(f"  {index}/{len(todo)}")
    write_judgments(
        out_path,
        results,
        run,
        {
            "judge_provider": args.judge_provider,
            "judge_model": args.judge_model,
            "judge_effort": args.effort if args.judge_provider == "anthropic" else None,
            "seed": args.seed,
        },
    )


# ----------------------------------------------------------------------------- batch
def _batch_dir(run: Run) -> Path:
    return run.dir / "judge_batches"


def batch_submit(args: argparse.Namespace) -> None:
    """Invia al Message Batches API tutte le risposte ancora senza giudizio (-50 % sui token).

    Lo stato (id del batch, corrispondenza custom_id -> risposta, modello, effort) resta in
    ``judge_batches/<id>.json``: ``batch-collect`` lo usa per scrivere ``judgments.csv``.
    """
    from judge_anthropic import batch_params, submit_batch

    run = Run(args.run)
    out_path = Path(args.out or run.dir / "judgments.csv")
    open_batches = [
        path.name
        for path in sorted(_batch_dir(run).glob("*.json"))
        if not json.loads(path.read_text(encoding="utf-8")).get("collected")
    ]
    if open_batches and not args.force:
        raise SystemExit(
            f"Batch non ancora raccolti: {', '.join(open_batches)}. Usa batch-collect "
            "(o --force per inviarne comunque un altro)."
        )
    _, todo = _pending(args, run, out_path)
    if not todo:
        print("Niente da giudicare.")
        return
    mapping, requests = {}, []
    for index, row in enumerate(todo, start=1):
        custom_id = f"r{index:05d}"  # l'API ammette solo [a-zA-Z0-9_-], max 64 caratteri
        mapping[custom_id] = {"question_id": row["question_id"], "pipeline": row["pipeline_requested"], "repetition": str(row.get("repetition", "1"))}
        requests.append({"custom_id": custom_id, "params": batch_params(args.judge_model, build_prompt(run, row), args.effort)})
    batch_id = submit_batch(requests)
    _batch_dir(run).mkdir(parents=True, exist_ok=True)
    write_json(
        _batch_dir(run) / f"{batch_id}.json",
        {
            "batch_id": batch_id,
            "judge_model": args.judge_model,
            "judge_effort": args.effort,
            "out": str(out_path),
            "requests": len(requests),
            "mapping": mapping,
            "submitted_at": datetime.now().astimezone().isoformat(),
            "collected": False,
        },
    )
    print(f"Batch inviato: {batch_id} ({len(requests)} richieste, {args.judge_model}, effort {args.effort}).")
    print("Di solito finisce entro un'ora (massimo 24 h). Poi: judge_answers.py batch-collect --run " + str(run.dir))


def batch_collect(args: argparse.Namespace) -> None:
    """Scarica i risultati dei batch inviati e li aggiunge a ``judgments.csv``."""
    from judge_anthropic import batch_results, batch_status

    run = Run(args.run)
    states = [
        (path, json.loads(path.read_text(encoding="utf-8")))
        for path in sorted(_batch_dir(run).glob("*.json"))
    ]
    states = [(path, state) for path, state in states if not state.get("collected")]
    if args.batch_id:
        states = [(path, state) for path, state in states if state["batch_id"] == args.batch_id]
    if not states:
        raise SystemExit("Nessun batch da raccogliere.")
    rows = {_row_key(row): row for row in run.rows}
    for path, state in states:
        status = batch_status(state["batch_id"])
        print(f"{state['batch_id']}: {status}")
        if status["status"] != "ended":
            print("  non ancora finito: riprova piu' tardi.")
            continue
        out_path = Path(state["out"])
        results, _ = _pending(args, run, out_path)
        done = {(r["question_id"], r["pipeline"], str(r.get("repetition", "1"))) for r in results}
        failures = 0
        for custom_id, outcome, error in batch_results(state["batch_id"]):
            target = state["mapping"].get(custom_id)
            if not target:
                continue
            key = (target["question_id"], target["pipeline"], target["repetition"])
            if key in done:
                continue
            failures += bool(error)
            results.append(judgment_row(rows[key], outcome or {}, error, "anthropic-batch", state["judge_model"]))
        write_judgments(
            out_path,
            results,
            run,
            {
                "judge_provider": "anthropic-batch",
                "judge_model": state["judge_model"],
                "judge_effort": state["judge_effort"],
                "batch_discount": "Message Batches API: -50 % sul prezzo dei token",
                "batch_ids": [state["batch_id"]],
            },
        )
        state["collected"] = True
        state["collected_at"] = datetime.now().astimezone().isoformat()
        state["failures"] = failures
        write_json(path, state)
        if failures:
            print(f"  {failures} richieste senza giudizio: batch-submit le reinvia.")


HUMAN_FIELDS = {
    "verdetto_umano": "verdetto: " + ", ".join(VERDICTS),
    "errori_aggiuntivi_umano": "si / no",
    "fedelta_umana": "fedelta: " + ", ".join(FAITHFULNESS),
}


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
    evidence_md = [
        "# Evidenza delle risposte da annotare",
        "",
        "Per ogni item: l'evidenza che il sistema aveva davanti quando ha risposto. Serve per il "
        "giudizio di fedelta'. Compila le colonne in `human_review.csv`.",
        "",
        "Valori ammessi: " + "; ".join(f"`{k}` = {v}" for k, v in HUMAN_FIELDS.items()),
        "",
    ]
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
                **{field: "" for field in HUMAN_FIELDS},
                "note": "",
            }
        )
        key_rows.append({"item_id": item_id, "question_id": judged["question_id"], "pipeline": judged["pipeline"]})
        evidence_md += [
            f"## {item_id}",
            "",
            f"**Domanda:** {row['question']}",
            "",
            f"**Risposta del sistema:** {row.get('answer', '')}",
            "",
            "```text",
            format_evidence(run.trace(row).get("citations", [])),
            "```",
            "",
        ]
    write_csv(Path(args.run) / "human_review.csv", review)
    write_csv(Path(args.run) / "human_review_key.csv", key_rows)
    (Path(args.run) / "human_review_evidenza.md").write_text("\n".join(evidence_md), encoding="utf-8")
    print(f"Scritti human_review.csv ({len(review)} righe), human_review_evidenza.md e human_review_key.csv in {args.run}")
    for field, allowed in HUMAN_FIELDS.items():
        print(f"  {field}: {allowed}")


def kappa(a: list[str], b: list[str]) -> float:
    from sklearn.metrics import cohen_kappa_score

    if len(set(a) | set(b)) < 2:
        return 1.0
    return float(cohen_kappa_score(a, b))


def _agreement_block(pairs: list[tuple[str, str]], binary, rng: random.Random, draws: int) -> dict:
    """Accordo su una dimensione: classi complete e versione binaria, con IC bootstrap."""
    human_b = [str(binary(h)) for h, _ in pairs]
    model_b = [str(binary(m)) for _, m in pairs]
    boot = []
    for _ in range(draws):
        idx = [rng.randrange(len(pairs)) for _ in pairs]
        boot.append(kappa([human_b[i] for i in idx], [model_b[i] for i in idx]))
    boot.sort()
    return {
        "n": len(pairs),
        "raw_agreement": sum(h == m for h, m in pairs) / len(pairs),
        "kappa": kappa([h for h, _ in pairs], [m for _, m in pairs]),
        "raw_agreement_binary": sum(h == m for h, m in zip(human_b, model_b)) / len(pairs),
        "kappa_binary": kappa(human_b, model_b),
        "kappa_binary_ci95": [boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot)) - 1]],
        "confusion": {f"{h} -> {m}": n for (h, m), n in sorted(Counter(pairs).items())},
    }


def _norm(value: str | None) -> str:
    return (value or "").strip().casefold().replace(" ", "_")


def agreement(args: argparse.Namespace) -> None:
    run_dir = Path(args.run)
    human = {r["item_id"]: r for r in read_csv(run_dir / "human_review.csv")}
    key = {r["item_id"]: r for r in read_csv(run_dir / "human_review_key.csv")}
    judged = {(r["question_id"], r["pipeline"]): r for r in read_csv(run_dir / "judgments.csv")}
    dims: dict[str, list[tuple[str, str]]] = {"verdetto": [], "errori_aggiuntivi": [], "fedelta": []}
    for item_id, row in human.items():
        mapping = key[item_id]
        model = judged.get((mapping["question_id"], mapping["pipeline"]), {})
        verdict = _norm(row.get("verdetto_umano"))
        if verdict in VERDICTS and model.get("verdict") in VERDICTS:
            dims["verdetto"].append((verdict, model["verdict"]))
        extra = _norm(row.get("errori_aggiuntivi_umano"))
        if extra in {"si", "sì", "no", "true", "false"} and model.get("extra_errors") not in (None, ""):
            dims["errori_aggiuntivi"].append(
                (str(parse_bool(extra, False)), str(parse_bool(model["extra_errors"], False)))
            )
        faith = _norm(row.get("fedelta_umana"))
        if faith in FAITHFULNESS and model.get("faithfulness") in FAITHFULNESS:
            dims["fedelta"].append((faith, model["faithfulness"]))
    if not dims["verdetto"]:
        raise SystemExit("Nessun verdetto umano valido in human_review.csv")
    rng = random.Random(args.seed)
    report = {
        "verdetto": _agreement_block(dims["verdetto"], lambda v: v in CORRECT_VERDICTS, rng, args.bootstrap),
        "interpretation": "kappa >= 0.6 sostanziale, >= 0.8 quasi perfetto (Landis & Koch, 1977)",
    }
    if dims["errori_aggiuntivi"]:
        report["errori_aggiuntivi"] = _agreement_block(dims["errori_aggiuntivi"], lambda v: v == "True", rng, args.bootstrap)
    if dims["fedelta"]:
        report["fedelta"] = _agreement_block(
            dims["fedelta"], lambda v: v in {"supportata", "non_applicabile"}, rng, args.bootstrap
        )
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
    bs = sub.add_parser("batch-submit", help="invia le risposte da giudicare al Message Batches API")
    bs.add_argument("--run", required=True)
    bs.add_argument("--judge-model", default="claude-sonnet-5-5")
    bs.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"],
                    help="fissato esplicitamente: il default di Sonnet 5.5 sarebbe high")
    bs.add_argument("--out")
    bs.add_argument("--all-repetitions", action="store_true")
    bs.add_argument("--force", action="store_true", help="invia anche se un batch precedente non e' stato raccolto")
    bc = sub.add_parser("batch-collect", help="scarica i risultati dei batch e scrive judgments.csv")
    bc.add_argument("--run", required=True)
    bc.add_argument("--batch-id")
    bc.add_argument("--all-repetitions", action="store_true")
    s = sub.add_parser("sample")
    s.add_argument("--run", required=True)
    s.add_argument("--n", type=int, default=60)
    s.add_argument("--seed", type=int, default=2026)
    a = sub.add_parser("agreement")
    a.add_argument("--run", required=True)
    a.add_argument("--bootstrap", type=int, default=2000)
    a.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    {
        "judge": judge,
        "batch-submit": batch_submit,
        "batch-collect": batch_collect,
        "sample": sample,
        "agreement": agreement,
    }[args.command](args)


if __name__ == "__main__":
    main()
