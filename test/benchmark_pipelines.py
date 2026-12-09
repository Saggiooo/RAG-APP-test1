"""Paired benchmark for the shared-index multi-pipeline RAG engine.

This runner preserves full answers, exact evidence, routes and component timings.
It intentionally does not call a hidden LLM judge: answer-quality scores must come
from an explicit evaluator or human rubric and can be joined by request_id.

Example:
    python test/benchmark_pipelines.py \
      --dataset test/dataset_pipelines.csv \
      --project-id 1 \
      --folder /absolute/path/to/documents \
      --prepare-all \
      --model qwen3:8b
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import statistics
import time
import unicodedata
from collections import Counter
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import requests


DEFAULT_PIPELINES = [
    "bm25_only",
    "dense_naive",
    "hybrid_rrf",
    "hybrid_reranked",
    "agentic_iterative",
    "adaptive_selective",
    "escalation_cascade",
    "selective_multimodal",
]


def parse_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(";") if item.strip()]


def load_dataset(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(
            f"Dataset non trovato: {path}. Copia dataset_pipelines_template.csv e compila i gold."
        )
    with path.open(newline="", encoding="utf-8") as stream:
        rows = [row for row in csv.DictReader(stream) if row.get("question", "").strip()]
    if not rows:
        raise SystemExit("Il dataset non contiene domande")
    return rows


def source_recall(citations: list[dict], gold_sources: list[str]) -> float | None:
    if not gold_sources:
        return None
    retrieved = {str(item.get("source", "")).casefold() for item in citations}
    hits = sum(
        1
        for gold in gold_sources
        if any(gold.casefold() == source or gold.casefold() in source for source in retrieved)
    )
    return hits / len(gold_sources)


def page_recall(citations: list[dict], gold_pages: list[str]) -> float | None:
    if not gold_pages:
        return None
    retrieved = {
        f"{item.get('source', '')}#{item.get('page')}".casefold()
        for item in citations
        if item.get("page") is not None
    }
    hits = sum(1 for gold in gold_pages if gold.casefold() in retrieved)
    return hits / len(gold_pages)


def chunk_recall(citations: list[dict], gold_chunk_ids: list[str]) -> float | None:
    if not gold_chunk_ids:
        return None
    retrieved = {str(item.get("chunk_id", "")) for item in citations}
    return sum(1 for chunk_id in gold_chunk_ids if chunk_id in retrieved) / len(gold_chunk_ids)


def chunk_ndcg(citations: list[dict], gold_chunk_ids: list[str]) -> float | None:
    """Binary nDCG on the stable shared chunk IDs, in returned rank order."""
    if not gold_chunk_ids:
        return None
    relevant = set(gold_chunk_ids)
    ranked = [str(item.get("chunk_id", "")) for item in citations]
    dcg = sum(
        (1.0 if chunk_id in relevant else 0.0) / math.log2(rank + 2)
        for rank, chunk_id in enumerate(ranked)
    )
    ideal_hits = min(len(relevant), len(ranked))
    ideal = sum(1.0 / math.log2(rank + 2) for rank in range(ideal_hits))
    return dcg / ideal if ideal else 0.0


def normalized_tokens(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    without_marks = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.findall(r"\w+", without_marks, flags=re.UNICODE)


def answer_token_f1(answer: str, ground_truth: str) -> float | None:
    gold = normalized_tokens(ground_truth)
    if not gold:
        return None
    predicted = normalized_tokens(answer)
    if not predicted:
        return 0.0
    overlap = sum((Counter(predicted) & Counter(gold)).values())
    if overlap == 0:
        return 0.0
    precision = overlap / len(predicted)
    recall = overlap / len(gold)
    return 2 * precision * recall / (precision + recall)


def parse_bool(value: str | None, default: bool = True) -> bool:
    normalized = (value or "").strip().casefold()
    if normalized in {"false", "0", "no", "n"}:
        return False
    if normalized in {"true", "1", "yes", "y", "si", "sì"}:
        return True
    return default


def detected_abstention(answer: str) -> bool:
    """Rifiuto = la risposta APRE con una formula di rifiuto.

    Il prompt grounded-citations-v2 usa la frase fissa "Non posso rispondere: l'evidenza
    non contiene questa informazione." e chiede di dichiarare le risposte parziali: una
    risposta che risponde a una parte e scrive "l'evidenza non contiene" sull'altra non e'
    un rifiuto (prova breve 09/12, C04). Si guardano quindi solo le prime 12 parole.
    """
    normalized = " ".join(normalized_tokens(answer)[:12])
    markers = (
        "non posso rispondere",
        "evidenza insufficiente",
        "informazioni insufficienti",
        "non e possibile determinare",
        "non e presente nell evidenza",
        "non emerge dall evidenza",
        "l evidenza non contiene",
    )
    return any(marker in normalized for marker in markers)


def percentile(values: list[float], quantile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def prepare_all(engine_url: str, project_id: int, folder: str, pipeline_id: str) -> dict:
    response = requests.post(
        f"{engine_url}/prepare",
        json={
            "project_id": project_id,
            "folder_path": folder,
            "pipeline_id": pipeline_id,
            "prepare_all": True,
        },
        timeout=3600,
    )
    response.raise_for_status()
    return response.json()


def query(
    engine_url: str,
    project_id: int,
    pipeline_id: str,
    question: str,
    model: str,
    top_k: int,
    openai_api_key: str = "",
) -> dict:
    response = requests.post(
        f"{engine_url}/query",
        json={
            "project_id": project_id,
            "pipeline_id": pipeline_id,
            "question": question,
            "model": model,
            "top_k": top_k,
            "history": [],
            "openai_api_key": openai_api_key or None,
        },
        timeout=1200,
    )
    response.raise_for_status()
    return response.json()


def engine_snapshot(engine_url: str, project_id: int) -> tuple[dict, dict]:
    status_response = requests.get(f"{engine_url}/status", timeout=30)
    status_response.raise_for_status()
    artifacts_response = requests.get(
        f"{engine_url}/projects/{project_id}/artifacts", timeout=30
    )
    artifacts_response.raise_for_status()
    return status_response.json(), artifacts_response.json()


def ollama_model_info(model: str) -> dict:
    """Digest, formato e quantizzazione del generatore Ollama: fissano la revisione del modello."""
    base = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    try:
        tags = requests.get(f"{base}/api/tags", timeout=30).json().get("models", [])
        show = requests.post(f"{base}/api/show", json={"model": model}, timeout=30).json()
    except (requests.RequestException, ValueError) as exc:
        return {"model": model, "error": str(exc)}
    digest = next((item.get("digest") for item in tags if item.get("name") == model), None)
    return {
        "model": model,
        "digest": digest,
        "details": show.get("details"),
        "capabilities": show.get("capabilities"),
    }


# Listino OpenAI standard per gpt-6-luna, USD per 1M token (letto il 09/12/2026 da
# https://developers.openai.com/docs/models/gpt-6-luna e /api/docs/pricing).
# Le immagini sono fatturate come token di input; i token di ragionamento sono
# gia' inclusi in output_tokens. Le scritture in cache costano 1,25x l'input: nella
# prova breve 14.961 dei 15.994 token di input erano scritture (pannello OpenAI,
# 0,0027 $ contro 0,0024 $ senza questa voce). Sovrascrivibile da riga di comando.
VISION_PRICES_USD_PER_MTOK = {
    "input": 0.10,
    "cached_input": 0.01,
    "cache_write": 0.125,
    "output": 0.50,
}
VISION_PRICES_SOURCE = "https://developers.openai.com/docs/models/gpt-6-luna (letto 2026-12-09)"
# Generatori cloud con listino noto (stesso listino della visione per gpt-6-luna).
CLOUD_GENERATOR_PRICES = {"gpt-6-luna": VISION_PRICES_USD_PER_MTOK}


def generation_cloud_cost_usd(metrics: dict, prices: dict[str, float]) -> float:
    """Costo dei token LLM cloud non di visione (risposta, piano e correzione di agentic).

    Il motore non riporta per queste chiamate le scritture in cache: tutto l'input si
    conta come scrittura (limite alto, +0,9 % nella prova breve della visione).
    """
    input_tokens = max(0, int(metrics.get("input_tokens", 0) or 0) - int(metrics.get("vision_input_tokens", 0) or 0))
    output_tokens = max(0, int(metrics.get("output_tokens", 0) or 0) - int(metrics.get("vision_output_tokens", 0) or 0))
    return (input_tokens * prices["cache_write"] + output_tokens * prices["output"]) / 1_000_000


WARMUP_QUESTION = "Di che cosa tratta in generale il documento principale della raccolta?"


def vision_cost_usd(metrics: dict, prices: dict[str, float]) -> tuple[float, str]:
    """Costo della chiamata VLM e base del calcolo.

    input = letto dalla cache + scritto in cache + resto; piu' output (ragionamento
    compreso). Se l'API non riporta le scritture in cache, tutto l'input non letto
    dalla cache si conta come scrittura: limite alto (prova breve: +0,9 % sul pannello).
    """
    input_tokens = int(metrics.get("vision_input_tokens", 0) or 0)
    output_tokens = int(metrics.get("vision_output_tokens", 0) or 0)
    if input_tokens == 0 and output_tokens == 0:
        return 0.0, "no_call"
    cached = min(int(metrics.get("vision_cached_input_tokens", 0) or 0), input_tokens)
    reported_writes = metrics.get("vision_cache_write_tokens")
    if reported_writes is None:
        writes, basis = input_tokens - cached, "upper_bound_cache_write"
    else:
        writes, basis = min(int(reported_writes), input_tokens - cached), "reported_cache_write"
    plain = input_tokens - cached - writes
    cost = (
        plain * prices["input"]
        + cached * prices["cached_input"]
        + writes * prices["cache_write"]
        + output_tokens * prices["output"]
    ) / 1_000_000
    return cost, basis


def warmup(engine_url: str, project_id: int, pipeline_id: str, model: str, top_k: int) -> dict:
    """Una domanda fuori dataset prima di ogni blocco di pipeline, non misurata.

    Carica generatore, reranker e CLIP cosi' che il primo item del blocco non paghi
    il caricamento. Va senza chiave OpenAI: il livello visuale degrada a OCR e non
    spende nulla.
    """
    started = time.perf_counter()
    try:
        result = query(engine_url, project_id, pipeline_id, WARMUP_QUESTION, model, top_k, "")
        metrics = result.get("benchmark", {})
        return {
            "pipeline": pipeline_id,
            "elapsed_sec": round(time.perf_counter() - started, 6),
            "generation_load_sec": metrics.get("generation_load_sec"),
            "vision_calls": metrics.get("vision_calls", 0),
            "error": "",
        }
    except Exception as exc:
        return {
            "pipeline": pipeline_id,
            "elapsed_sec": round(time.perf_counter() - started, 6),
            "error": str(exc),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Maxi confronto paired delle pipeline RAG")
    parser.add_argument("--dataset", default="test/dataset_pipelines.csv")
    parser.add_argument("--engine-url", default=os.getenv("RAG_ENGINE_URL", "http://127.0.0.1:8906"))
    parser.add_argument("--project-id", type=int, default=1)
    parser.add_argument("--folder", help="Root documenti; obbligatoria con --prepare-all")
    parser.add_argument("--prepare-all", action="store_true")
    parser.add_argument("--pipelines", default=",".join(DEFAULT_PIPELINES))
    parser.add_argument("--model", default="qwen3:8b")
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--results-dir", default="test/results")
    parser.add_argument(
        "--openai-api-key-env",
        default="OPENAI_API_KEY",
        help="Nome della variabile d'ambiente con la chiave per vision OpenAI; il valore non viene salvato.",
    )
    parser.add_argument("--no-warmup", action="store_true", help="Salta il riscaldamento per pipeline.")
    parser.add_argument("--vision-price-input", type=float, default=VISION_PRICES_USD_PER_MTOK["input"])
    parser.add_argument(
        "--vision-price-cached-input", type=float, default=VISION_PRICES_USD_PER_MTOK["cached_input"]
    )
    parser.add_argument(
        "--vision-price-cache-write", type=float, default=VISION_PRICES_USD_PER_MTOK["cache_write"]
    )
    parser.add_argument("--vision-price-output", type=float, default=VISION_PRICES_USD_PER_MTOK["output"])
    args = parser.parse_args()
    vision_prices = {
        "input": args.vision_price_input,
        "cached_input": args.vision_price_cached_input,
        "cache_write": args.vision_price_cache_write,
        "output": args.vision_price_output,
    }
    openai_api_key = os.getenv(args.openai_api_key_env, "").strip()

    pipelines = [value.strip() for value in args.pipelines.split(",") if value.strip()]
    dataset_path = Path(args.dataset)
    dataset = load_dataset(dataset_path)
    dataset_sha256 = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    engine_url = args.engine_url.rstrip("/")
    if args.prepare_all:
        if not args.folder:
            raise SystemExit("--folder è obbligatoria con --prepare-all")
        print("Preparazione condivisa di tutti gli artifact...")
        prepared = prepare_all(engine_url, args.project_id, args.folder, pipelines[0])
        print(json.dumps(prepared.get("benchmark", {}), ensure_ascii=False, indent=2))

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = Path(args.results_dir) / f"pipelines_{timestamp}"
    output_dir.mkdir(parents=True, exist_ok=False)
    engine_status, artifact_status = engine_snapshot(engine_url, args.project_id)
    corpus_version = artifact_status.get("corpus_version", "")
    manifest = {
        "created_at": datetime.now().astimezone().isoformat(),
        "dataset": str(dataset_path.resolve()),
        "dataset_sha256": dataset_sha256,
        "engine_url": engine_url,
        "project_id": args.project_id,
        "corpus_version": corpus_version,
        "pipelines": pipelines,
        "model": args.model,
        "generator_model_info": ollama_model_info(args.model),
        # AGENTS.md: risultati locali e con modello cloud vanno tenuti separati.
        "generator_provider": "openai" if args.model in CLOUD_GENERATOR_PRICES else "ollama",
        "results_class": "cloud-model" if args.model in CLOUD_GENERATOR_PRICES else "local-only",
        "generator_prices_usd_per_mtok": CLOUD_GENERATOR_PRICES.get(args.model),
        "top_k": args.top_k,
        "repetitions": args.repetitions,
        "vision_credentials_available": bool(openai_api_key),
        "execution_order": "pipeline-major (ripetizione > pipeline > domanda)",
        "warmup": (
            "nessuno"
            if args.no_warmup
            else "nessuno: generatore cloud, niente da caricare in memoria (e senza chiave risponderebbe 400)"
            if args.model in CLOUD_GENERATOR_PRICES
            else "1 domanda fuori dataset per blocco, senza chiave vision"
        ),
        "vision_prices_usd_per_mtok": vision_prices,
        "vision_prices_source": VISION_PRICES_SOURCE,
        "engine_status": engine_status,
        "artifact_status": artifact_status,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    rows: list[dict[str, Any]] = []
    warmups: list[dict[str, Any]] = []

    # Ordine "pipeline-major": tutte le domande di una pipeline, poi la successiva.
    # Con l'ordine per domanda, una pipeline che ricostruisce lo stesso prompt della
    # precedente (es. la cascata ferma al livello 1 = hybrid_rrf) trova il prompt gia'
    # nella cache KV di Ollama e risulta 2-3 volte piu' veloce (prova breve 09/12).
    for repetition in range(1, args.repetitions + 1):
        for pipeline_id in pipelines:
            # Il riscaldamento va senza chiave: con un generatore cloud fallirebbe (400) e
            # non servirebbe comunque, perche' non c'e' un modello locale da caricare.
            if not args.no_warmup and args.model not in CLOUD_GENERATOR_PRICES:
                print(f"[{repetition}/{args.repetitions}] riscaldamento {pipeline_id}")
                warmups.append({"repetition": repetition, **warmup(
                    engine_url, args.project_id, pipeline_id, args.model, args.top_k
                )})
            for item_index, item in enumerate(dataset, start=1):
                question = item["question"].strip()
                gold_sources = parse_list(item.get("gold_sources", ""))
                gold_pages = parse_list(item.get("gold_pages", ""))
                gold_chunk_ids = parse_list(item.get("gold_chunk_ids", ""))
                ground_truth = item.get("ground_truth", "").strip()
                answerable = parse_bool(item.get("answerable", "true"))
                print(
                    f"[{repetition}/{args.repetitions}] "
                    f"Q{item_index}/{len(dataset)} {pipeline_id}: {question[:65]}"
                )
                started = time.perf_counter()
                row: dict[str, Any] = {
                    "repetition": repetition,
                    "question_id": item.get("question_id") or f"q{item_index:04d}",
                    "category": item.get("category", ""),
                    "question": question,
                    "ground_truth": ground_truth,
                    "gold_sources": ";".join(gold_sources),
                    "gold_pages": ";".join(gold_pages),
                    "gold_chunk_ids": ";".join(gold_chunk_ids),
                    "answerable": answerable,
                    "pipeline_requested": pipeline_id,
                    "dataset_sha256": dataset_sha256,
                    "corpus_version": corpus_version,
                    "model": args.model,
                    "top_k": args.top_k,
                    "error": "",
                }
                try:
                    result = query(
                        engine_url,
                        args.project_id,
                        pipeline_id,
                        question,
                        args.model,
                        args.top_k,
                        openai_api_key,
                    )
                    citations = result.get("citations", [])
                    metrics = result.get("benchmark", {})
                    trace_path = output_dir / (
                        f"{row['question_id']}-{pipeline_id}-r{repetition}.json"
                    )
                    trace_path.write_text(
                        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
                    )
                    row.update(
                        {
                            "request_id": result.get("request_id", ""),
                            "pipeline_executed": result.get("pipeline", ""),
                            "route": json.dumps(result.get("route", {}), ensure_ascii=False),
                            "answer": result.get("answer", ""),
                            "n_citations": len(citations),
                            "citation_syntax_valid": result.get("citation_audit", {}).get("valid"),
                            "source_recall": source_recall(citations, gold_sources),
                            "page_recall": page_recall(citations, gold_pages),
                            "chunk_recall": chunk_recall(citations, gold_chunk_ids),
                            "chunk_ndcg": chunk_ndcg(citations, gold_chunk_ids),
                            "answer_token_f1": answer_token_f1(result.get("answer", ""), ground_truth),
                            "abstained": detected_abstention(result.get("answer", "")),
                            "answerability_correct": (
                                detected_abstention(result.get("answer", "")) != answerable
                            ),
                            "requires_visual": parse_bool(item.get("requires_visual", "false"), False),
                            "total_latency_sec": metrics.get("total_latency_sec"),
                            "rag_latency_sec": metrics.get("rag_latency_sec"),
                            "retrieval_latency_sec": metrics.get("retrieval_latency_sec"),
                            "reranking_latency_sec": metrics.get("reranking_latency_sec"),
                            "visual_latency_sec": metrics.get("visual_latency_sec"),
                            "generation_latency_sec": metrics.get("generation_latency_sec"),
                            # Scomposizione Ollama: caricamento modello, lettura prompt
                            # (~0 se il prefisso e' in cache KV), generazione.
                            "generation_load_sec": metrics.get("generation_load_sec"),
                            "generation_prompt_eval_sec": metrics.get("generation_prompt_eval_sec"),
                            "generation_eval_sec": metrics.get("generation_eval_sec"),
                            # Cascata con salita su rifiuto: generazioni totali e risposte scartate.
                            "generation_calls": metrics.get("generation_calls", 1),
                            "refusal_escalations": metrics.get("refusal_escalations", 0),
                            "vision_calls": metrics.get("vision_calls", 0),
                            "vision_input_tokens": metrics.get("vision_input_tokens", 0),
                            "vision_cached_input_tokens": metrics.get("vision_cached_input_tokens", 0),
                            "vision_output_tokens": metrics.get("vision_output_tokens", 0),
                            "vision_reasoning_tokens": metrics.get("vision_reasoning_tokens", 0),
                            "vision_api_latency_sec": metrics.get("vision_api_latency_sec", 0.0),
                            "vision_verdict": metrics.get("vision_verdict") or "",
                            "visual_discarded": metrics.get("visual_discarded", False),
                            "vision_cache_write_tokens": metrics.get("vision_cache_write_tokens"),
                            "vision_cost_usd": round(vision_cost_usd(metrics, vision_prices)[0], 8),
                            "vision_cost_basis": vision_cost_usd(metrics, vision_prices)[1],
                            "generation_cloud_cost_usd": (
                                round(generation_cloud_cost_usd(metrics, CLOUD_GENERATOR_PRICES[args.model]), 8)
                                if args.model in CLOUD_GENERATOR_PRICES
                                else 0.0
                            ),
                            "input_tokens": metrics.get("input_tokens"),
                            "output_tokens": metrics.get("output_tokens"),
                            "retrieval_input_tokens": metrics.get("retrieval_input_tokens"),
                            "retrieval_output_tokens": metrics.get("retrieval_output_tokens"),
                            "vision_images_sent": (result.get("route", {}) or {}).get("vision_images_sent")
                            or ((result.get("route", {}) or {}).get("visual", {}) or {}).get("vision_images_sent")
                            or 0,
                            "ram_usage_mb": metrics.get("ram_usage_mb"),
                            "rag_engine_cpu_percent": metrics.get("rag_engine_cpu_percent"),
                            "trace_file": str(trace_path),
                        }
                    )
                except Exception as exc:
                    row["error"] = str(exc)
                    row["client_elapsed_sec"] = round(time.perf_counter() - started, 6)
                rows.append(row)

    fieldnames = sorted({key for row in rows for key in row})
    csv_path = output_dir / "results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    summary: dict[str, dict[str, Any]] = {}
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["pipeline_requested"]].append(row)
    for pipeline_id, items in grouped.items():
        successful = [row for row in items if not row.get("error")]
        latencies = [float(row["total_latency_sec"]) for row in successful if row.get("total_latency_sec") is not None]
        source_recalls = [float(row["source_recall"]) for row in successful if row.get("source_recall") is not None]
        page_recalls = [float(row["page_recall"]) for row in successful if row.get("page_recall") is not None]
        chunk_recalls = [float(row["chunk_recall"]) for row in successful if row.get("chunk_recall") is not None]
        chunk_ndcgs = [float(row["chunk_ndcg"]) for row in successful if row.get("chunk_ndcg") is not None]
        answer_f1s = [float(row["answer_token_f1"]) for row in successful if row.get("answer_token_f1") is not None]
        answerability = [bool(row["answerability_correct"]) for row in successful if row.get("answerability_correct") is not None]
        vision_rows = [row for row in successful if int(row.get("vision_calls") or 0) > 0]
        vision_costs = [float(row["vision_cost_usd"]) for row in vision_rows]
        load_events = [
            row for row in successful if float(row.get("generation_load_sec") or 0.0) > 1.0
        ]
        summary[pipeline_id] = {
            "runs": len(items),
            "successes": len(successful),
            "success_rate": len(successful) / len(items) if items else 0,
            "latency_mean_sec": statistics.fmean(latencies) if latencies else None,
            "latency_p50_sec": percentile(latencies, 0.50),
            "latency_p95_sec": percentile(latencies, 0.95),
            "source_recall_mean": statistics.fmean(source_recalls) if source_recalls else None,
            "page_recall_mean": statistics.fmean(page_recalls) if page_recalls else None,
            "chunk_recall_mean": statistics.fmean(chunk_recalls) if chunk_recalls else None,
            "chunk_ndcg_mean": statistics.fmean(chunk_ndcgs) if chunk_ndcgs else None,
            "answer_token_f1_mean": statistics.fmean(answer_f1s) if answer_f1s else None,
            "answerability_accuracy": statistics.fmean(answerability) if answerability else None,
            # Righe in cui Ollama ha ricaricato il modello (>1 s): latenza da leggere a parte.
            "generation_load_events": len(load_events),
            "generation_calls": sum(int(row.get("generation_calls") or 1) for row in successful),
            "refusal_escalations": sum(int(row.get("refusal_escalations") or 0) for row in successful),
            "vision_calls": len(vision_rows),
            "vision_images": sum(int(row.get("vision_images_sent") or 0) for row in vision_rows),
            "vision_discarded": sum(1 for row in vision_rows if row.get("visual_discarded")),
            "vision_input_tokens": sum(int(row.get("vision_input_tokens") or 0) for row in vision_rows),
            "vision_cached_input_tokens": sum(
                int(row.get("vision_cached_input_tokens") or 0) for row in vision_rows
            ),
            "vision_output_tokens": sum(int(row.get("vision_output_tokens") or 0) for row in vision_rows),
            "vision_reasoning_tokens": sum(
                int(row.get("vision_reasoning_tokens") or 0) for row in vision_rows
            ),
            "vision_cost_usd_total": round(sum(vision_costs), 6),
            "generation_cloud_cost_usd_total": round(
                sum(float(row.get("generation_cloud_cost_usd") or 0.0) for row in successful), 6
            ),
            "vision_cost_usd_per_visual_call_mean": statistics.fmean(vision_costs) if vision_costs else None,
            "vision_cost_usd_per_question_mean": (
                sum(vision_costs) / len(successful) if successful else None
            ),
        }
    manifest["warmups"] = warmups
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    summary_path = output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Risultati: {csv_path}")
    print(f"Riepilogo: {summary_path}")


if __name__ == "__main__":
    main()
