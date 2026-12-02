"""Divisione del dataset in validation e test PER DOCUMENTO (passo 4).

Due domande che condividono un documento finiscono nella stessa parte, cosi' le soglie
tarate sul validation non "vedono" i documenti del test (niente leakage). I documenti
collegati da domande di confronto formano un unico gruppo (union-find).

L'assegnazione dei gruppi e' greedy e bilancia il numero di domande per categoria;
il seed rende la divisione riproducibile. Le domande senza risposta (senza fonte)
vengono distribuite alternando per categoria.

Esempio:
    python test/eval/split_dataset.py --dataset test/dataset_tesi.csv --out test/dataset_tesi_split.csv
"""

from __future__ import annotations

import argparse
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_dataset, parse_list, write_csv  # noqa: E402


class UnionFind:
    def __init__(self):
        self.parent: dict[str, str] = {}

    def find(self, item: str) -> str:
        self.parent.setdefault(item, item)
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, a: str, b: str) -> None:
        self.parent[self.find(a)] = self.find(b)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--validation-share", type=float, default=0.5)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    dataset = load_dataset(args.dataset)
    uf = UnionFind()
    sourceless: list[str] = []
    for question_id, item in dataset.items():
        sources = [source.casefold() for source in parse_list(item.get("gold_sources"))]
        if not sources:
            sourceless.append(question_id)
            continue
        for source in sources:
            uf.find(source)
        for source in sources[1:]:
            uf.union(sources[0], source)

    groups: dict[str, list[str]] = defaultdict(list)
    for question_id, item in dataset.items():
        sources = [source.casefold() for source in parse_list(item.get("gold_sources"))]
        if sources:
            groups[uf.find(sources[0])].append(question_id)

    rng = random.Random(args.seed)
    ordered_groups = sorted(groups.values(), key=lambda ids: (-len(ids), sorted(ids)[0]))
    rng.shuffle(ordered_groups)
    ordered_groups.sort(key=len, reverse=True)

    totals = Counter(item.get("category", "") for item in dataset.values())
    target = {category: count * args.validation_share for category, count in totals.items()}
    counts = {"validation": Counter(), "test": Counter()}
    sizes = {"validation": 0, "test": 0}
    total_size = len(dataset)
    for ids in ordered_groups:
        group_categories = Counter(dataset[qid].get("category", "") for qid in ids)

        def deficit(split: str) -> float:
            share = args.validation_share if split == "validation" else 1 - args.validation_share
            category_gap = sum(
                max(0.0, (target[c] if split == "validation" else totals[c] - target[c]) - counts[split][c]) * n
                for c, n in group_categories.items()
            )
            size_gap = share * total_size - sizes[split]
            return category_gap + 0.1 * size_gap

        split = max(("validation", "test"), key=deficit)
        for qid in ids:
            dataset[qid]["split"] = split
        counts[split].update(group_categories)
        sizes[split] += len(ids)

    by_category: dict[str, list[str]] = defaultdict(list)
    for qid in sourceless:
        by_category[dataset[qid].get("category", "")].append(qid)
    for category, ids in by_category.items():
        rng.shuffle(ids)
        for qid in ids:
            share_val = counts["validation"][category] / max(1, totals[category])
            split = "validation" if share_val < args.validation_share else "test"
            dataset[qid]["split"] = split
            counts[split][category] += 1
            sizes[split] += 1

    fieldnames = list(next(iter(dataset.values())).keys())
    write_csv(args.out, list(dataset.values()), fieldnames)
    print(f"Scritto {args.out}")
    print(f"{'categoria':<14}{'validation':>12}{'test':>8}")
    for category in sorted(totals):
        print(f"{category:<14}{counts['validation'][category]:>12}{counts['test'][category]:>8}")
    print(f"{'TOTALE':<14}{sizes['validation']:>12}{sizes['test']:>8}")
    documents = {"validation": set(), "test": set()}
    for item in dataset.values():
        for source in parse_list(item.get("gold_sources")):
            documents[item["split"]].add(source.casefold())
    overlap = documents["validation"] & documents["test"]
    print(f"Documenti in validation: {len(documents['validation'])}, test: {len(documents['test'])}, condivisi: {len(overlap)}")


if __name__ == "__main__":
    main()
