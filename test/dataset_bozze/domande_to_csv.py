"""Converte le domande (markdown) nel dataset CSV della valutazione.

Legge ``domande.md`` e la tabella "Forma della risposta" del riepilogo, e scrive le colonne
di ``test/dataset_pipelines_template.csv`` piu' ``answer_form`` e ``origin``. Sezioni:

- ``--SINTETICI/<file>.pdf--`` / ``--ESTERNI/<file>.pdf--``: domande su un solo documento
  (``**S01-1**``, ``**E01-1**``...), con le righe ``- Tipo``, ``- Risposta attesa``, ``- Pagina``;
- ``--COMPARE--``: domande su due documenti (``**C01**``...), con ``- Fonte 1/2: `<file>`, p. N``;
- ``--SENZA RISPOSTA--``: domande ``unanswerable`` (``**N01**``...), senza fonti gold
  (il "documento piu' vicino" e' solo una nota).

Le pagine sono quelle del PDF (uguali al campo ``page`` dei chunk). Dalla riga ``Pagina``
si prendono i numeri fuori dalle parentesi; ``PAGE_OVERRIDES`` corregge i casi in cui
la riga cita pagine di contesto che non contengono la risposta.

Esempio:
    python3 test/dataset_bozze/domande_to_csv.py --out test/dataset_tesi.csv
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = [
    "question_id",
    "category",
    "question",
    "ground_truth",
    "gold_sources",
    "gold_pages",
    "gold_chunk_ids",
    "answerable",
    "requires_visual",
    "answer_form",
    "origin",
]
# Domande su un solo documento riviste e modificate da Simone; compare e unanswerable
# proposte da Claude e poi riviste da Simone (09/12/2026), quindi tutte "human_edited".
ORIGIN_BY_SECTION = {"single": "human_edited", "compare": "human_edited", "unanswerable": "human_edited"}
# Pagine citate solo come contesto (la risposta non e' li').
PAGE_OVERRIDES = {
    "E07-3": [27],  # p. 26 spiega il metodo con un esempio diverso; la risposta e' nella Figura 1.2
}
FORM_SLUGS = {
    "Valore o nome singolo": "valore",
    "Più valori o confronto": "piu_valori",
    "Sì/no con condizioni o eccezioni": "si_no",
    "Procedura": "procedura",
    "Elenco": "elenco",
    "Calcolo": "calcolo",
    "Definizione o descrizione": "definizione",
    "Spiegazione": "perche",
    "Rifiuto": "rifiuto",
}

SECTION = re.compile(r"^--(?:(SINTETICI|ESTERNI)/(.+?\.pdf)|(COMPARE)|(SENZA RISPOSTA))--$")
QID = r"[SE]\d\d-\d+|[CN]\d\d"
QUESTION = re.compile(rf"^\*\*({QID})\*\* (.+)$")
FIELD = re.compile(r"^- (Tipo|Risposta attesa|Pagina|Pagine): (.+)$")
SOURCE = re.compile(r"^- Fonte \d: `([^`]+\.pdf)`, (.+)$")


def parse_pages(text: str) -> list[int]:
    without_notes = re.sub(r"\([^)]*\)", " ", text)
    pages: list[int] = []
    for start, end in re.findall(r"(\d+)(?:\s*-\s*(\d+))?", without_notes):
        first = int(start)
        last = int(end) if end else first
        pages.extend(range(first, last + 1))
    return list(dict.fromkeys(pages))


def parse_forms(markdown: str) -> dict[str, str]:
    forms: dict[str, str] = {}
    for line in markdown.splitlines():
        if not line.startswith("| ") or "|---" in line:
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != 3:
            continue
        label = next((slug for prefix, slug in FORM_SLUGS.items() if cells[0].startswith(prefix)), None)
        if label:
            for qid in re.findall(QID, cells[2]):
                forms[qid] = label
    return forms


def parse(markdown: str) -> list[dict[str, str]]:
    forms = parse_forms(markdown)
    rows: list[dict[str, str]] = []
    section, source = "", ""
    current: dict | None = None
    for line in markdown.splitlines():
        if match := SECTION.match(line.strip()):
            if match[1]:
                section, source = "single", f"{match[1].lower()}/{match[2]}"
            else:
                section, source = ("compare" if match[3] else "unanswerable"), ""
            continue
        if match := QUESTION.match(line):
            current = {"question_id": match[1], "question": match[2].strip(), "section": section, "gold": []}
            if section == "single":
                current["gold"].append((source, None))
            rows.append(current)
            continue
        if current is None:
            continue
        if match := FIELD.match(line):
            key = "Pagina" if match[1] == "Pagine" else match[1]
            current.setdefault(key, match[2].strip())
        elif match := SOURCE.match(line):
            current["gold"].append((match[1], parse_pages(match[2])))

    out = []
    for row in rows:
        qid, section, category = row["question_id"], row["section"], row["Tipo"]
        gold: list[tuple[str, list[int]]] = []
        if section == "single":
            pages = PAGE_OVERRIDES.get(qid) or parse_pages(row["Pagina"])
            gold = [(row["gold"][0][0], pages)]
        elif section == "compare":
            gold = row["gold"]
            if len(gold) != 2:
                raise SystemExit(f"{qid}: una compare deve avere due fonti, trovate {len(gold)}")
        if any(not pages for _, pages in gold):
            raise SystemExit(f"{qid}: fonte senza pagine")
        expected = "unanswerable" if section == "unanswerable" else ("compare" if section == "compare" else None)
        if expected and category != expected or not expected and category in {"compare", "unanswerable"}:
            raise SystemExit(f"{qid}: tipo {category!r} non coerente con la sezione {section!r}")
        out.append(
            {
                "question_id": qid,
                "category": category,
                "question": row["question"],
                "ground_truth": row["Risposta attesa"],
                "gold_sources": ";".join(src for src, _ in gold),
                "gold_pages": ";".join(f"{src}#{page}" for src, pages in gold for page in pages),
                "gold_chunk_ids": "",
                "answerable": "false" if section == "unanswerable" else "true",
                "requires_visual": "true" if category == "visual" else "false",
                "answer_form": forms.get(qid, ""),
                "origin": ORIGIN_BY_SECTION[section],
            }
        )
    missing = [r["question_id"] for r in out if not r["answer_form"]]
    if missing:
        raise SystemExit(f"Forma della risposta mancante per: {', '.join(missing)}")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--domande", default=str(HERE / "domande.md"))
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    rows = parse(Path(args.domande).read_text(encoding="utf-8"))
    with Path(args.out).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Scritte {len(rows)} domande in {args.out}")


if __name__ == "__main__":
    main()
