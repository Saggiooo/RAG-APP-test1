"""
Benchmark RAGAS-style con LLM-as-Judge locale (Ollama)
======================================================
Valuta i provider RAG sulle tre metriche standard del framework RAGAS,
implementate in locale (nessuna API cloud, structured output JSON di Ollama):

  1. FAITHFULNESS (fedeltà al contesto)
     La risposta viene scomposta in claim atomici; ogni claim viene verificato
     contro il contesto recuperato. Score = claim supportati / claim totali.

  2. ANSWER RELEVANCY (pertinenza della risposta)
     Doppia misura: (a) giudizio LLM 0-1 sulla pertinenza risposta<->domanda,
     (b) cosine similarity embedding domanda<->risposta.

  3. CONTEXT PRECISION (precisione del retrieval)
     Ogni chunk recuperato viene giudicato rilevante/irrilevante rispetto alla
     ground truth. Score = Average Precision sul ranking dei chunk
     (premia i chunk rilevanti nelle prime posizioni).

Uso:
  python benchmark_ragas.py [--dataset dataset_ragas.csv] [--judge qwen2.5:7b]
                            [--providers agent_rag,naive_rag] [--project-id 1]

Prerequisiti: provider attivi (porte 8906/8907), progetto indicizzato, Ollama attivo.
Output: results/ragas_scored_<timestamp>.csv + riepilogo a terminale.
"""

import argparse
import csv
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import requests
from sentence_transformers import SentenceTransformer

# ---------------------------------------------------------
# CONFIG
# ---------------------------------------------------------
OLLAMA = "http://127.0.0.1:11434"
PROVIDER_URLS = {
    "agent_rag": "http://127.0.0.1:8906",
    "naive_rag": "http://127.0.0.1:8907",
}
EMBED_MODEL = "intfloat/multilingual-e5-small"  # stesso embedder dei provider
RESULTS_DIR = Path(__file__).parent / "results"

SAMPLE_DATASET = [
    {
        "question": "Di cosa parla il documento principale?",
        "ground_truth": "Compila questo campo con la risposta ideale attesa.",
        "keywords": "parola1;parola2",
    },
]

# ---------------------------------------------------------
# LLM JUDGE (Ollama, structured output JSON)
# ---------------------------------------------------------
def judge_json(prompt: str, model: str, retries: int = 2) -> dict | None:
    """Chiama Ollama in modalità JSON e ritorna il dict, con retry."""
    for _ in range(retries + 1):
        try:
            r = requests.post(
                f"{OLLAMA}/api/generate",
                json={"model": model, "prompt": prompt, "stream": False, "format": "json"},
                timeout=300,
            )
            r.raise_for_status()
            return json.loads(r.json().get("response", "{}"))
        except Exception as e:
            print(f"   [Judge] ⚠️ retry: {e}")
            time.sleep(1)
    return None

# ---------------------------------------------------------
# METRICA 1: FAITHFULNESS
# ---------------------------------------------------------
def eval_faithfulness(answer: str, contexts: list[str], judge_model: str) -> float | None:
    ctx = "\n---\n".join(contexts)[:8000]
    prompt = f"""Sei un valutatore rigoroso di sistemi RAG. Rispondi SOLO con JSON.

CONTESTO FORNITO AL SISTEMA:
{ctx}

RISPOSTA GENERATA DAL SISTEMA:
{answer[:4000]}

Compito:
1. Scomponi la risposta in claim fattuali atomici (max 10).
2. Per ciascun claim indica se è supportato dal CONTESTO (true) o se è
   inventato/non verificabile dal contesto (false).

JSON: {{"claims": [{{"text": "...", "supported": true}}, ...]}}"""
    data = judge_json(prompt, judge_model)
    if not data or not isinstance(data.get("claims"), list) or not data["claims"]:
        return None
    claims = data["claims"]
    supported = sum(1 for c in claims if c.get("supported") is True)
    return round(supported / len(claims), 4)

# ---------------------------------------------------------
# METRICA 2: ANSWER RELEVANCY
# ---------------------------------------------------------
def eval_answer_relevancy_llm(question: str, answer: str, judge_model: str) -> float | None:
    prompt = f"""Sei un valutatore di sistemi QA. Rispondi SOLO con JSON.

DOMANDA: {question}
RISPOSTA: {answer[:4000]}

Quanto la risposta è pertinente e completa rispetto alla domanda?
(1.0 = risponde pienamente; 0.5 = parziale o divagante; 0.0 = fuori tema o "non lo so")
JSON: {{"relevancy": 0.0}}"""
    data = judge_json(prompt, judge_model)
    if not data:
        return None
    try:
        return round(max(0.0, min(1.0, float(data.get("relevancy", 0)))), 4)
    except (TypeError, ValueError):
        return None

def eval_answer_relevancy_cosine(question: str, answer: str, embedder) -> float:
    q = embedder.encode([f"query: {question}"], normalize_embeddings=True)[0]
    a = embedder.encode([f"passage: {answer[:2000]}"], normalize_embeddings=True)[0]
    return round(float(max(0.0, np.dot(q, a))), 4)

# ---------------------------------------------------------
# METRICA 3: CONTEXT PRECISION (Average Precision sul ranking)
# ---------------------------------------------------------
def eval_context_precision(question: str, ground_truth: str, contexts: list[str], judge_model: str) -> float | None:
    if not contexts:
        return 0.0
    relevances = []
    for ctx in contexts[:10]:  # limita il costo: primi 10 chunk
        prompt = f"""Sei un valutatore di retrieval. Rispondi SOLO con JSON.

DOMANDA: {question}
RISPOSTA IDEALE ATTESA: {ground_truth}

CHUNK RECUPERATO:
{ctx[:1500]}

Questo chunk contiene informazioni utili per produrre la risposta ideale?
JSON: {{"relevant": true}}"""
        data = judge_json(prompt, judge_model)
        relevances.append(bool(data.get("relevant")) if data else False)

    if not any(relevances):
        return 0.0
    # Average Precision: media delle precision@k nelle posizioni dei chunk rilevanti
    ap, hits = 0.0, 0
    for k, rel in enumerate(relevances, start=1):
        if rel:
            hits += 1
            ap += hits / k
    return round(ap / hits, 4)

# ---------------------------------------------------------
# RUNNER
# ---------------------------------------------------------
def query_provider(provider: str, project_id: int, question: str, model: str) -> dict:
    url = PROVIDER_URLS[provider]
    r = requests.post(
        f"{url}/query",
        json={"project_id": project_id, "question": question, "model": model},
        timeout=600,
    )
    r.raise_for_status()
    return r.json()

def load_dataset(path: Path) -> list[dict]:
    if not path.exists():
        print(f"⚠️ Dataset non trovato: creo template in {path}")
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["question", "ground_truth", "keywords"])
            w.writeheader()
            w.writerows(SAMPLE_DATASET)
        print("   Compila il CSV (question, ground_truth, keywords) e rilancia.")
        raise SystemExit(1)
    with open(path, newline="", encoding="utf-8") as f:
        return [row for row in csv.DictReader(f) if row.get("question", "").strip()]

def main():
    ap = argparse.ArgumentParser(description="Benchmark RAGAS-style con judge locale")
    ap.add_argument("--dataset", default=str(Path(__file__).parent / "dataset_ragas.csv"))
    ap.add_argument("--judge", default="qwen2.5:7b", help="Modello Ollama usato come giudice")
    ap.add_argument("--gen-model", default="qwen2.5:7b", help="Modello usato dai provider per generare")
    ap.add_argument("--providers", default="agent_rag,naive_rag")
    ap.add_argument("--project-id", type=int, default=1)
    args = ap.parse_args()

    providers = [p.strip() for p in args.providers.split(",") if p.strip() in PROVIDER_URLS]
    dataset = load_dataset(Path(args.dataset))
    print(f"📊 {len(dataset)} domande × {len(providers)} provider | judge={args.judge}")

    print("⏳ Caricamento embedder di valutazione...")
    embedder = SentenceTransformer(EMBED_MODEL)

    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / f"ragas_scored_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
    fieldnames = [
        "provider", "question", "pipeline", "answer_preview",
        "faithfulness", "answer_relevancy_llm", "answer_relevancy_cos", "context_precision",
        "n_contexts", "total_latency_sec", "input_tokens", "output_tokens", "error",
    ]

    rows = []
    for provider in providers:
        for i, item in enumerate(dataset, 1):
            q = item["question"].strip()
            gt = item.get("ground_truth", "").strip()
            print(f"\n[{provider}] ({i}/{len(dataset)}) {q[:70]}...")
            row = {k: "" for k in fieldnames}
            row.update({"provider": provider, "question": q})
            try:
                res = query_provider(provider, args.project_id, q, args.gen_model)
                answer = res.get("answer", "")
                contexts = res.get("contexts", [])
                bench = res.get("benchmark", {})

                row["pipeline"] = res.get("pipeline", "")
                row["answer_preview"] = answer[:150].replace("\n", " ")
                row["n_contexts"] = len(contexts)
                row["total_latency_sec"] = bench.get("total_latency_sec", "")
                row["input_tokens"] = bench.get("input_tokens", "")
                row["output_tokens"] = bench.get("output_tokens", "")

                print("   → faithfulness...")
                row["faithfulness"] = eval_faithfulness(answer, contexts, args.judge)
                print("   → answer relevancy...")
                row["answer_relevancy_llm"] = eval_answer_relevancy_llm(q, answer, args.judge)
                row["answer_relevancy_cos"] = eval_answer_relevancy_cosine(q, answer, embedder)
                if gt:
                    print("   → context precision...")
                    row["context_precision"] = eval_context_precision(q, gt, contexts, args.judge)
            except Exception as e:
                row["error"] = str(e)
                print(f"   ❌ {e}")
            rows.append(row)

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    # --- Riepilogo aggregato per provider ---
    print("\n" + "=" * 62)
    print(f"{'Provider':<12} {'Faith.':>8} {'Rel.LLM':>8} {'Rel.Cos':>8} {'CtxPrec':>8} {'Lat(s)':>8}")
    print("-" * 62)
    for provider in providers:
        pr = [r for r in rows if r["provider"] == provider and not r["error"]]
        def avg(key):
            vals = [float(r[key]) for r in pr if r[key] not in ("", None)]
            return f"{np.mean(vals):.3f}" if vals else "n/a"
        print(f"{provider:<12} {avg('faithfulness'):>8} {avg('answer_relevancy_llm'):>8} "
              f"{avg('answer_relevancy_cos'):>8} {avg('context_precision'):>8} {avg('total_latency_sec'):>8}")
    print("=" * 62)
    print(f"\n💾 Risultati: {out_path}")

if __name__ == "__main__":
    main()
