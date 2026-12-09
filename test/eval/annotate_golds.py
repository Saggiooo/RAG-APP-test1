"""Proposta e conferma dei chunk gold (passo 3 del piano di lavoro).

1. ``suggest``: per ogni domanda prende i chunk dei documenti/pagine gold indicati nel
   dataset, li ordina per sovrapposizione con risposta+domanda e scrive un CSV di
   revisione con N candidati. Simone segna ``x`` nella colonna ``seleziona``.
2. ``apply``: legge il CSV revisionato e scrive ``gold_chunk_ids`` nel dataset.

Gli ID sono quelli stabili esposti da ``/projects/<id>/chunks`` (AGENTS.md).

Esempio:
    python test/eval/annotate_golds.py suggest --dataset test/dataset_tesi.csv \\
        --project-id 2 --out test/gold_review.csv
    python test/eval/annotate_golds.py apply --dataset test/dataset_tesi.csv \\
        --review test/gold_review.csv --out test/dataset_tesi.csv
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_dataset, parse_bool, parse_list, read_csv, token_overlap, write_csv  # noqa: E402


def fetch_chunks(engine_url: str, project_id: int) -> tuple[list[dict], str]:
    chunks: list[dict] = []
    offset = 0
    corpus_version = ""
    while True:
        response = requests.get(
            f"{engine_url}/projects/{project_id}/chunks",
            params={"offset": offset, "limit": 1000},
            timeout=120,
        )
        response.raise_for_status()
        data = response.json()
        corpus_version = data.get("corpus_version", "")
        chunks.extend(data["chunks"])
        offset += len(data["chunks"])
        if not data["chunks"] or offset >= int(data["total"]):
            return chunks, corpus_version


def source_matches(relative_path: str, gold: str) -> bool:
    relative_path, gold = relative_path.casefold(), gold.casefold().strip()
    return relative_path == gold or relative_path.endswith("/" + gold) or relative_path.endswith(gold)


def page_wanted(chunk: dict, gold_pages: list[str]) -> bool:
    if not gold_pages:
        return True
    for item in gold_pages:
        source, _, page = item.rpartition("#")
        if source_matches(chunk["relative_path"], source) and str(chunk.get("page")) == page.strip():
            return True
    return False


def suggest(args: argparse.Namespace) -> None:
    dataset = load_dataset(args.dataset)
    chunks, corpus_version = fetch_chunks(args.engine_url.rstrip("/"), args.project_id)
    print(f"Chunk nel progetto: {len(chunks)} (corpus {corpus_version[:12]})")
    rows: list[dict] = []
    for question_id, item in dataset.items():
        if not parse_bool(item.get("answerable"), True):
            continue  # le domande senza risposta non hanno chunk gold
        gold_sources = parse_list(item.get("gold_sources"))
        gold_pages = parse_list(item.get("gold_pages"))
        pool = [
            chunk
            for chunk in chunks
            if any(source_matches(chunk["relative_path"], gold) for gold in gold_sources)
        ]
        on_page = [chunk for chunk in pool if page_wanted(chunk, gold_pages)]
        candidates = on_page or pool
        if not candidates:
            print(f"ATTENZIONE {question_id}: nessun chunk per le fonti {gold_sources}")
            continue
        reference = f"{item.get('ground_truth', '')} {item.get('ground_truth', '')} {item.get('question', '')}"
        ranked = sorted(
            candidates,
            key=lambda chunk: token_overlap(reference, chunk.get("text", "")),
            reverse=True,
        )
        # Con piu' pagine gold (compare, multihop) i migliori N globali possono
        # escludere un'intera pagina o fonte: si tengono i migliori N per pagina.
        groups: dict[tuple, list[dict]] = {}
        for chunk in ranked:
            groups.setdefault((chunk["relative_path"], chunk.get("page")), []).append(chunk)
        if on_page and len(groups) > 1:
            kept = {id(chunk) for group in groups.values() for chunk in group[: args.candidates]}
            scored = [chunk for chunk in ranked if id(chunk) in kept]
        else:
            scored = ranked[: args.candidates]
        already = set(parse_list(item.get("gold_chunk_ids")))
        for rank, chunk in enumerate(scored, start=1):
            rows.append(
                {
                    "question_id": question_id,
                    "domanda": item.get("question", ""),
                    "risposta_attesa": item.get("ground_truth", ""),
                    "rank": rank,
                    "seleziona": "x" if chunk["chunk_id"] in already else "",
                    "fonte": chunk["relative_path"],
                    "pagina": chunk.get("page"),
                    "sovrapposizione": round(token_overlap(reference, chunk.get("text", "")), 3),
                    "testo": " ".join(str(chunk.get("text", "")).split())[: args.preview_chars],
                    "chunk_id": chunk["chunk_id"],
                }
            )
    write_csv(args.out, rows)
    print(f"Scritto {args.out}: {len(rows)} candidati. Segna 'x' nella colonna 'seleziona'.")


def apply(args: argparse.Namespace) -> None:
    dataset = load_dataset(args.dataset)
    selected: dict[str, list[str]] = {}
    for row in read_csv(args.review):
        if (row.get("seleziona") or "").strip().casefold() in {"x", "si", "sì", "1", "true"}:
            selected.setdefault(row["question_id"], []).append(row["chunk_id"])
    missing = []
    for question_id, item in dataset.items():
        if question_id in selected:
            item["gold_chunk_ids"] = ";".join(dict.fromkeys(selected[question_id]))
        elif parse_bool(item.get("answerable"), True) and not item.get("gold_chunk_ids"):
            missing.append(question_id)
    fieldnames = list(next(iter(dataset.values())).keys())
    if "gold_chunk_ids" not in fieldnames:
        fieldnames.append("gold_chunk_ids")
    write_csv(args.out, list(dataset.values()), fieldnames)
    print(f"Aggiornate {len(selected)} domande in {args.out}.")
    if missing:
        print(f"Domande con risposta ancora senza chunk gold ({len(missing)}): {', '.join(missing)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("suggest")
    s.add_argument("--dataset", required=True)
    s.add_argument("--project-id", type=int, required=True)
    s.add_argument("--engine-url", default=os.getenv("RAG_ENGINE_URL", "http://127.0.0.1:8906"))
    s.add_argument("--out", default="test/gold_review.csv")
    s.add_argument("--candidates", type=int, default=5)
    s.add_argument("--preview-chars", type=int, default=500)
    a = sub.add_parser("apply")
    a.add_argument("--dataset", required=True)
    a.add_argument("--review", required=True)
    a.add_argument("--out", required=True)
    args = parser.parse_args()
    {"suggest": suggest, "apply": apply}[args.command](args)


if __name__ == "__main__":
    main()
