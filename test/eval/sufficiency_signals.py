"""Segnali di sufficienza dell'evidenza sulle domande di VALIDATION (solo recupero, niente LLM).

Per ogni domanda di validazione calcola l'evidenza dei recuperi che alimentano
``evidence_sufficiency`` nelle pipeline adattive (sonda ibrida della adaptive e livello 1
della cascata, densa, ibrida con reranker = testo della multimodale e livello 2 della
cascata) e ne salva i segnali grezzi (miglior similarita' densa, margine, miglior punteggio
del reranker, numero di passaggi) con l'etichetta "l'evidenza contiene almeno un chunk gold".
Le domande senza risposta hanno etichetta 0. Le domande di test non vengono lette.

Uso (nel container del motore):
    test/eval/run.sh test/eval/sufficiency_signals.py --project-id 2 \
        --dataset test/dataset_tesi_split.csv --out test/results/calibrazione_sufficienza
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402,F401  (aggiunge il motore a sys.path)
from common import write_json  # noqa: E402

from rag_engine.pipelines import dense_retrieve, hybrid_retrieve, rerank_evidence  # noqa: E402
from rag_engine.store import ProjectStore  # noqa: E402

FIELDS = ["question_id", "category", "answerable", "retrieval", "label", "best_dense", "dense_margin",
          "best_reranker", "evidence_count", "gold_found"]


def signals(evidence) -> dict[str, float | None]:
    dense = sorted((item.scores["dense"] for item in evidence if "dense" in item.scores), reverse=True)
    rerank = sorted((item.scores["reranker"] for item in evidence if "reranker" in item.scores), reverse=True)
    return {
        "best_dense": round(dense[0], 6) if dense else None,
        "dense_margin": round(dense[0] - dense[1], 6) if len(dense) > 1 else None,
        "best_reranker": round(rerank[0], 6) if rerank else None,
        "evidence_count": len(evidence),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project-id", type=int, required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--top-k", type=int, default=4)
    args = parser.parse_args()

    rows = [r for r in csv.DictReader(open(args.dataset, encoding="utf-8")) if r.get("split") == "validation"]
    if not rows:
        raise SystemExit("Nessuna domanda di validazione: serve la colonna split")
    store = ProjectStore(args.project_id)
    k = args.top_k
    out_rows = []
    for row in rows:
        question = row["question"]
        gold = {g for g in re.split(r"[;,|\s]+", row.get("gold_chunk_ids", "")) if g}
        probe = hybrid_retrieve(store, [question], max(k, 6))
        sets = {"hybrid_rrf": probe[:k], "dense_naive": dense_retrieve(store, question, k)}
        # i segnali di rrf vanno letti PRIMA del reranker, che scrive il suo punteggio
        # sugli stessi oggetti della sonda (nel motore il livello rrf non lo vede mai)
        measured = {name: signals(evidence) for name, evidence in sets.items()}
        sets["hybrid_reranked"] = rerank_evidence(question, probe, k)
        measured["hybrid_reranked"] = signals(sets["hybrid_reranked"])
        for name, evidence in sets.items():
            found = sum(1 for item in evidence if item.chunk_id in gold)
            out_rows.append({
                "question_id": row["question_id"], "category": row["category"], "answerable": row["answerable"],
                "retrieval": name, "label": int(found > 0), "gold_found": found, **measured[name],
            })
        print(row["question_id"], {n: int(any(i.chunk_id in gold for i in e)) for n, e in sets.items()}, flush=True)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "signals_validation.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(out_rows)
    write_json(out / "signals_meta.json", {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "project_id": args.project_id,
        "dataset": args.dataset,
        "dataset_sha256": hashlib.sha256(Path(args.dataset).read_bytes()).hexdigest(),
        "split": "validation",
        "questions": len(rows),
        "top_k": k,
        "retrievals": ["hybrid_rrf", "dense_naive", "hybrid_reranked"],
        "label": "almeno un chunk gold nell'evidenza (0 per le domande senza risposta)",
    })


if __name__ == "__main__":
    main()
