"""Prepara (ingestion + indici) il corpus della tesi e ne produce il resoconto.

Lancio (dal Mac, nella cartella del repository; ``caffeinate`` evita lo stop
del Mac durante le ore di elaborazione):

    caffeinate -i test/eval/run.sh test/eval/ingest_corpus.py --project-id 2 \
        --folder /documents/CORPUS_TESI

Cosa fa:

1. controlli preliminari: motore raggiungibile, cartella e PDF leggibili, pagine
   totali, spazio su disco, memoria, revisioni dei modelli fissate;
2. chiama ``POST /prepare`` sul motore (tutte le pipeline, senza timeout lato
   client: il lavoro gira dentro il processo del motore, con il suo lock);
3. mentre lavora segue il log JSONL del motore e stampa l'avanzamento;
4. alla fine scrive in ``test/results/ingestion/<run_id>/``:
   ``events.jsonl`` (log grezzo), ``summary.json``, ``per_document.csv`` e
   ``report.md`` (tabelle pronte per la tesi).

Seguire l'avanzamento da un altro terminale (o dopo aver chiuso quello di lancio;
Ctrl+C esce dal monitoraggio, l'ingestion nel motore continua):

    test/eval/run.sh test/eval/ingest_corpus.py --watch --project-id 2

Solo resoconto di un log esistente:

    test/eval/run.sh test/eval/ingest_corpus.py --report-only \
        /data/projects/2/ingestion_logs/<run_id>.jsonl
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path
from typing import Any

import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
ENGINE = os.environ.get("RAG_ENGINE_URL", "http://rag-engine:8906").rstrip("/")
SUPPORTED = {".pdf", ".docx", ".txt", ".md", ".csv", ".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


# ---------------------------------------------------------------- utilità
def fmt_sec(value: float | None) -> str:
    if value is None:
        return "-"
    value = float(value)
    if value < 60:
        return f"{value:.1f} s"
    minutes, seconds = divmod(int(round(value)), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d} min" if hours else f"{minutes} min {seconds:02d} s"


def num(value: Any, digits: int = 1) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{value:,}".replace(",", ".")


def read_events(path: Path) -> list[dict[str, Any]]:
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            events.append(json.loads(line))
    return events


def pdf_pages(path: Path) -> int | None:
    try:
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(str(path))
        try:
            return len(pdf)
        finally:
            pdf.close()
    except Exception:
        return None


# ---------------------------------------------------------------- controlli
def preflight(project_id: int, folder: Path, sec_per_page: float) -> dict[str, Any]:
    problems: list[str] = []
    warnings: list[str] = []
    try:
        status = requests.get(f"{ENGINE}/status", timeout=10).json()
    except Exception as exc:
        raise SystemExit(f"Motore non raggiungibile su {ENGINE}: {exc}")
    for key in ("embedding_model_revision", "reranker_model_revision", "visual_model_revision"):
        if status.get(key) in (None, "", "default"):
            problems.append(f"{key} non fissata ({status.get(key)!r})")
    if not folder.is_dir():
        raise SystemExit(f"Cartella non trovata: {folder}")
    files = sorted(
        p for p in folder.rglob("*")
        if p.is_file() and p.suffix.casefold() in SUPPORTED
        and not any(part.startswith(".") for part in p.relative_to(folder).parts)
    )
    if not files:
        problems.append("nessun documento supportato nella cartella")
    rows = []
    total_pages = 0
    for path in files:
        pages = pdf_pages(path) if path.suffix.casefold() == ".pdf" else None
        if path.suffix.casefold() == ".pdf" and pages is None:
            problems.append(f"PDF illeggibile: {path.relative_to(folder)}")
        total_pages += pages or 0
        rows.append((path.relative_to(folder).as_posix(), pages, path.stat().st_size))
    free_gb = shutil.disk_usage(DATA_DIR).free / 1024**3
    # Stima prudente: ~0,6 MB su disco per pagina (immagini pagina e ritagli JPEG).
    need_gb = total_pages * 0.6 / 1024
    if free_gb < need_gb * 2:
        problems.append(f"spazio libero {free_gb:.1f} GB, servono circa {need_gb:.1f} GB (x2 margine)")
    try:
        import psutil

        mem_gb = psutil.virtual_memory().total / 1024**3
        if mem_gb < 6:
            warnings.append(f"memoria disponibile al container {mem_gb:.1f} GB: rischio esaurimento")
    except Exception:
        mem_gb = None
    print(f"Motore: {ENGINE}  parser={status.get('pdf_parser')}  profilo={status.get('ingestion_profile', '-')}")
    print(f"Modelli: E5@{status.get('embedding_model_revision')}  reranker@{status.get('reranker_model_revision')}  CLIP@{status.get('visual_model_revision')}")
    print(f"Documenti: {len(files)}  pagine PDF: {total_pages}  spazio libero: {free_gb:.1f} GB  RAM: {mem_gb and round(mem_gb, 1)} GB")
    for name, pages, size in rows:
        print(f"  {pages or '-':>5} pag  {size / 1024**2:6.1f} MB  {name}")
    print(f"Stima tempo (a {sec_per_page:.1f} s/pagina): {fmt_sec(total_pages * sec_per_page)}")
    for warning in warnings:
        print(f"ATTENZIONE: {warning}")
    if problems:
        for problem in problems:
            print(f"PROBLEMA: {problem}")
        raise SystemExit("Controlli preliminari non superati: ingestion non avviata.")
    return {"documents": len(files), "pages": total_pages, "files": rows, "engine_status": status}


# ---------------------------------------------------------------- avanzamento
def corpus_pages(folder: Path) -> dict[str, int]:
    """Pagine per documento (path relativo), per percentuale e tempo residuo."""
    pages: dict[str, int] = {}
    if folder.is_dir():
        for path in folder.rglob("*.pdf"):
            relative = path.relative_to(folder)
            if not any(part.startswith(".") for part in relative.parts):
                pages[relative.as_posix()] = pdf_pages(path) or 0
    return pages


class Progress:
    """Pagine fatte sul totale e stima del tempo residuo (solo pagine elaborate)."""

    def __init__(self, pages_by_doc: dict[str, int] | None = None):
        self.pages_by_doc = dict(pages_by_doc or {})
        self.total = sum(self.pages_by_doc.values())
        self.done = 0
        self.current = 0
        self.work_seconds = 0.0
        self.doc_started_at = 0.0

    def line(self, elapsed: float) -> str:
        if not self.total:
            return ""
        done = self.done + self.current
        pct = done / self.total * 100
        rate = self.work_seconds / self.done if self.done else None
        if rate is None and self.current and elapsed > self.doc_started_at:
            rate = (elapsed - self.doc_started_at) / self.current
        eta = f"  residuo ~{fmt_sec((self.total - done) * rate)}" if rate else ""
        return f"  | totale {done}/{self.total} pag ({pct:.0f}%){eta}"

    def handle(self, event: dict[str, Any]) -> None:
        kind = event.get("event")
        if kind == "run_start" and not self.pages_by_doc:
            self.pages_by_doc = corpus_pages(Path(str(event.get("folder", ""))))
            self.total = sum(self.pages_by_doc.values())
        elif kind == "doc_skipped":
            # Documenti già pronti: escono dal totale da elaborare.
            self.total -= self.pages_by_doc.get(str(event.get("document")), 0)
        elif kind == "doc_start":
            self.current = 0
            self.doc_started_at = float(event.get("elapsed_sec") or 0)
        elif kind == "docling_window":
            self.current = int((event.get("pages") or [0, 0])[1] or 0)
        elif kind == "doc_end":
            pages = event.get("pages") or self.pages_by_doc.get(str(event.get("document")), 0)
            self.done += int(pages or 0)
            self.current = 0
            self.work_seconds += float(event.get("seconds") or 0)


def latest_log(log_dir: Path, started_after: float = 0.0) -> Path | None:
    if not log_dir.exists():
        return None
    candidates = [p for p in log_dir.glob("*.jsonl") if p.stat().st_mtime >= started_after - 1]
    return max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None


def follow(
    log_dir: Path,
    started_after: float,
    stop: threading.Event,
    progress: Progress | None = None,
    path: Path | None = None,
) -> None:
    """Stampa l'avanzamento leggendo il log JSONL del motore (si ferma a run_end)."""
    progress = progress or Progress()
    position = 0
    while not stop.is_set():
        if path is None:
            path = latest_log(log_dir, started_after)
            if path is not None:
                print(f"Log del motore: {path}", flush=True)
        if path is not None and path.exists():
            with path.open(encoding="utf-8") as stream:
                stream.seek(position)
                for line in stream:
                    if not line.endswith("\n"):
                        break
                    position += len(line.encode("utf-8"))
                    event = json.loads(line)
                    progress.handle(event)
                    print_event(event, progress)
                    if event.get("event") in {"run_end", "run_error"}:
                        stop.set()
        stop.wait(2)


def print_event(event: dict[str, Any], progress: Progress | None = None) -> None:
    kind = event.get("event")
    elapsed = float(event.get("elapsed_sec") or 0)
    clock = fmt_sec(elapsed)
    tail = progress.line(elapsed) if progress else ""
    if kind == "run_start":
        print(f"[{clock}] avvio preparazione: {event.get('folder')}  profilo={event.get('config', {}).get('ingestion_profile')}", flush=True)
    elif kind == "doc_start":
        print(f"[{clock}] ({event.get('index')}/{event.get('total_documents')}) {event.get('document')}", flush=True)
    elif kind == "docling_window":
        first, last = event.get("pages", [None, None])
        print(
            f"[{clock}]     pagine {first}-{last}/{event.get('total_pages')}  "
            f"{event.get('seconds')} s  stato={event.get('status')}  RAM={event.get('rss_mb')} MB{tail}",
            flush=True,
        )
    elif kind == "doc_end":
        chunks = (event.get("chunks") or {}).get("count")
        print(
            f"[{clock}]   -> {event.get('status')} in {fmt_sec(event.get('seconds'))}  "
            f"{event.get('sec_per_page') or '-'} s/pag  chunk={chunks}  picco RAM={event.get('peak_rss_mb')} MB"
            + (f"  ERRORE: {event.get('error')}" if event.get("error") else "")
            + (f"  FALLBACK: {event.get('docling_error')}" if event.get("docling_error") else "")
            + tail,
            flush=True,
        )
    elif kind == "doc_skipped":
        print(f"[{clock}] invariato, saltato: {event.get('document')}", flush=True)
    elif kind == "stage":
        print(f"[{clock}] fase {event.get('stage')}: {fmt_sec(event.get('seconds'))}", flush=True)
    elif kind == "run_end":
        print(f"[{clock}] fine preparazione", flush=True)
    elif kind == "run_error":
        print(f"[{clock}] ERRORE: {event.get('error')}", flush=True)


def watch(project_id: int) -> None:
    """Si riaggancia all'ultima preparazione del progetto (anche già finita)."""
    log_dir = DATA_DIR / "projects" / str(project_id) / "ingestion_logs"
    path = latest_log(log_dir)
    if path is None:
        raise SystemExit(f"Nessun log in {log_dir}")
    stop = threading.Event()
    try:
        follow(log_dir, 0.0, stop, Progress(), path)
    except KeyboardInterrupt:
        print("\nUscito dal monitoraggio (l'ingestion nel motore continua).")


# ---------------------------------------------------------------- resoconto
STAGE_LABELS = {
    "layout": "Layout (modello Heron)",
    "ocr": "OCR (Tesseract)",
    "table_structure": "Tabelle (TableFormer)",
    "page_parse": "Lettura PDF",
    "page_init": "Preparazione pagine",
    "layout_postprocess": "Post-elaborazione layout",
    "reading_order": "Ordine di lettura",
    "doc_assemble": "Assemblaggio documento",
    "page_assemble": "Assemblaggio pagine",
    "doc_enrich": "Arricchimento",
}


def write_report(log_path: Path, out_root: Path, preflight_info: dict[str, Any] | None = None) -> Path:
    events = read_events(log_path)
    start = next((e for e in events if e["event"] == "run_start"), {})
    end = next((e for e in reversed(events) if e["event"] == "run_end"), None)
    errors = [e for e in events if e["event"] == "run_error"]
    docs = [e for e in events if e["event"] == "doc_end"]
    windows = [e for e in events if e["event"] == "docling_window"]
    stages = {e["stage"]: e for e in events if e["event"] == "stage"}
    run_id = log_path.stem
    out = out_root / run_id
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy2(log_path, out / "events.jsonl")
    summary_path = log_path.with_name(f"{run_id}.summary.json")
    if summary_path.exists():
        shutil.copy2(summary_path, out / "summary.json")
    if preflight_info:
        (out / "preflight.json").write_text(
            json.dumps({k: v for k, v in preflight_info.items() if k != "engine_status"}
                       | {"engine_status": preflight_info.get("engine_status")},
                       ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )

    fields = [
        "document", "status", "parser", "pages", "seconds", "sec_per_page", "docling_seconds",
        "postprocess_seconds", "windows", "failed_windows", "tables", "pictures",
        "adaptive_ocr_pages", "visual_elements", "chunks", "chunk_median", "chunk_mean",
        "chunk_under_200", "suspect_text_chunks", "peak_rss_mb", "error",
    ]
    stage_names: list[str] = []
    for doc in docs:
        for name in (doc.get("docling_stage_seconds") or {}):
            if name not in stage_names and name != "pipeline_total":
                stage_names.append(name)
    with (out / "per_document.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields + [f"stage_{name}_sec" for name in stage_names])
        for doc in docs:
            chunks = doc.get("chunks") or {}
            row = {
                **doc,
                "chunks": chunks.get("count"),
                "chunk_median": chunks.get("median"),
                "chunk_mean": chunks.get("mean"),
                "chunk_under_200": chunks.get("under_200"),
                "suspect_text_chunks": len(doc.get("suspect_text_chunks") or []),
                "error": doc.get("error") or doc.get("docling_error") or "",
            }
            stage_values = doc.get("docling_stage_seconds") or {}
            writer.writerow([row.get(f, "") for f in fields] + [stage_values.get(n, "") for n in stage_names])

    ok_docs = [d for d in docs if d.get("status") == "ready"]
    pdf_docs = [d for d in ok_docs if d.get("pages")]
    total_pages = sum(d["pages"] for d in pdf_docs)
    doc_seconds = sum(d.get("seconds") or 0 for d in pdf_docs)
    stage_totals: dict[str, float] = {}
    for doc in pdf_docs:
        for name, seconds in (doc.get("docling_stage_seconds") or {}).items():
            stage_totals[name] = stage_totals.get(name, 0.0) + float(seconds)
    pipeline_total = stage_totals.pop("pipeline_total", None)
    total_chunks = sum((d.get("chunks") or {}).get("count", 0) for d in ok_docs)
    fallback = [d for d in docs if "fallback" in str(d.get("parser", ""))]
    failed = [d for d in docs if d.get("status") != "ready"]
    failed_windows = [w for w in windows if str(w.get("status")) != "success"]
    config = start.get("config", {})
    host = start.get("host", {})
    timings = (end or {}).get("timings", {})

    lines = [
        f"# Resoconto ingestion `{run_id}`",
        "",
        f"Log: `{log_path}` — copiato in `events.jsonl`.",
        "",
        "## Configurazione",
        "",
        "| Parametro | Valore |",
        "|---|---|",
    ]
    for key, value in config.items():
        lines.append(f"| `{key}` | `{value}` |")
    lines += [
        f"| host | {host.get('platform')} · {host.get('cpu_count')} CPU · {num(host.get('memory_total_mb'))} MB RAM · torch {host.get('torch_threads')} thread |",
        "",
        "## Totali",
        "",
        "| Misura | Valore |",
        "|---|---|",
        f"| Documenti elaborati | {len(ok_docs)} (falliti: {len(failed)}, fallback PDFium: {len(fallback)}) |",
        f"| Pagine PDF | {num(total_pages)} |",
        f"| Chunk totali | {num(total_chunks)} |",
        f"| Tempo ingestion testuale (Docling + chunking) | {fmt_sec(timings.get('ingestion_sec'))} |",
        f"| Tempo medio per pagina (PDF) | {num(doc_seconds / total_pages, 2) if total_pages else '-'} s |",
        f"| Embedding E5 | {fmt_sec(timings.get('dense_indexing_sec'))} |",
        f"| Pagine visuali + CLIP | {fmt_sec(timings.get('visual_indexing_sec'))} |",
        f"| Totale preparazione | {fmt_sec(timings.get('total_sec'))} |",
        f"| CPU media del motore | {num(timings.get('rag_engine_cpu_percent'))} % |",
        f"| Picco RAM campionato (motore) | {num(timings.get('ram_peak_mb'))} MB |",
        f"| Finestre Docling non riuscite | {len(failed_windows)} su {len(windows)} |",
        "",
        "Nota: il picco RAM è il massimo *campionato* (ogni 50–200 ms) dell'RSS del processo, non il picco esatto del kernel.",
        "",
        "## Tempo per fase di Docling (somma su tutti i PDF)",
        "",
        "| Fase | Secondi | Quota |",
        "|---|---:|---:|",
    ]
    stage_sum = sum(stage_totals.values()) or 1.0
    for name, seconds in sorted(stage_totals.items(), key=lambda item: -item[1]):
        lines.append(f"| {STAGE_LABELS.get(name, name)} | {num(seconds)} | {num(seconds / stage_sum * 100)} % |")
    if pipeline_total is not None:
        lines.append(f"| *Totale pipeline Docling (misurato)* | {num(pipeline_total)} | |")
    lines += [
        "",
        "Le fasi di Docling possono sovrapporsi (pipeline a thread), quindi la somma delle fasi può differire dal totale misurato.",
        "",
        "## Per documento",
        "",
        "| Documento | Pag. | Tempo | s/pag | OCR pag. | Tabelle | Figure | Chunk | Mediana car. | Sospetti | Picco RAM MB |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for doc in docs:
        chunks = doc.get("chunks") or {}
        name = doc.get("document", "")
        if doc.get("status") != "ready":
            name += " **(FALLITO)**"
        elif "fallback" in str(doc.get("parser", "")):
            name += " *(fallback)*"
        lines.append(
            f"| {name} | {num(doc.get('pages'))} | {fmt_sec(doc.get('seconds'))} | "
            f"{num(doc.get('sec_per_page'), 2)} | {num(doc.get('adaptive_ocr_pages'))} | "
            f"{num(doc.get('tables'))} | {num(doc.get('pictures'))} | {num(chunks.get('count'))} | "
            f"{num(chunks.get('median'))} | {len(doc.get('suspect_text_chunks') or [])} | {num(doc.get('peak_rss_mb'))} |"
        )
    modalities = (end or {}).get("modalities") or {}
    if modalities:
        lines += ["", "## Chunk per tipo", "", "| Tipo | Chunk |", "|---|---:|"]
        for name, count in sorted(modalities.items(), key=lambda item: -item[1]):
            lines.append(f"| {name} | {num(count)} |")
    lines += [
        "",
        "*OCR pag.* = pagine il cui testo è stato sostituito dall'OCR adattivo; *Sospetti* = chunk testuali con almeno 25 parole ma meno del 4 % di parole funzionali (indicatore di testo illeggibile, non una misura esatta).",
    ]
    skipped_total: dict[str, int] = {}
    for doc in docs:
        for label, count in (doc.get("skipped_items") or {}).items():
            skipped_total[label] = skipped_total.get(label, 0) + int(count)
    if skipped_total:
        lines += ["", "## Elementi Docling non indicizzati come testo", "", "| Elemento | Quantità |", "|---|---:|"]
        for label, count in sorted(skipped_total.items(), key=lambda item: -item[1]):
            lines.append(f"| {label} | {num(count)} |")
    suspects = [(doc.get("document"), item) for doc in docs for item in (doc.get("suspect_text_chunks") or [])]
    if suspects:
        lines += ["", "## Chunk sospetti (primi 20)", "", "| Documento | Pag. | Parole funzionali | Anteprima |", "|---|---:|---:|---|"]
        for name, item in suspects[:20]:
            preview = str(item.get("preview", "")).replace("|", "/").replace("\n", " ")[:90]
            lines.append(f"| {name} | {item.get('page')} | {item.get('function_word_ratio')} | {preview} |")
    problems = failed + fallback
    if problems or failed_windows or errors:
        lines += ["", "## Problemi", ""]
        for doc in problems:
            lines.append(f"- `{doc.get('document')}`: {doc.get('error') or doc.get('docling_error')}")
        for window in failed_windows:
            lines.append(f"- `{window.get('document')}` pagine {window.get('pages')}: stato {window.get('status')}, errori {window.get('errors')}")
        for error in errors:
            lines.append(f"- run: {error.get('error')}")
    if end is None:
        lines += ["", "**Attenzione: il log non contiene `run_end` (preparazione interrotta o ancora in corso).**"]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Resoconto scritto in {out}")
    return out


# ---------------------------------------------------------------- main
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project-id", type=int)
    parser.add_argument("--folder", type=Path)
    parser.add_argument("--pipeline", default="escalation_cascade")
    parser.add_argument("--sec-per-page", type=float, default=3.0, help="solo per la stima iniziale")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "test" / "results" / "ingestion")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--yes", action="store_true", help="non chiedere conferma dopo i controlli")
    parser.add_argument("--report-only", type=Path, help="genera solo il resoconto da un log JSONL")
    parser.add_argument("--watch", action="store_true", help="segue l'ultima preparazione del progetto")
    args = parser.parse_args()

    if args.report_only:
        write_report(args.report_only, args.out)
        return
    if args.watch:
        if args.project_id is None:
            parser.error("--watch richiede --project-id")
        watch(args.project_id)
        return
    if args.project_id is None or args.folder is None:
        parser.error("servono --project-id e --folder (oppure --report-only)")

    info = preflight(args.project_id, args.folder, args.sec_per_page)
    if args.preflight_only:
        return
    if not args.yes and sys.stdin.isatty():
        if input("Avviare l'ingestion? [s/N] ").strip().casefold() not in {"s", "si", "sì", "y"}:
            return

    log_dir = DATA_DIR / "projects" / str(args.project_id) / "ingestion_logs"
    started = time.time()
    stop = threading.Event()
    pages_by_doc = {name: pages or 0 for name, pages, _size in info["files"]}
    watcher = threading.Thread(
        target=follow, args=(log_dir, started, stop, Progress(pages_by_doc)), daemon=True
    )
    watcher.start()
    try:
        response = requests.post(
            f"{ENGINE}/prepare",
            json={
                "project_id": args.project_id,
                "folder_path": str(args.folder),
                "pipeline_id": args.pipeline,
                "prepare_all": True,
            },
            timeout=None,
        )
    finally:
        time.sleep(3)
        stop.set()
        watcher.join(timeout=5)
    if response.status_code >= 400:
        raise SystemExit(f"Il motore ha risposto {response.status_code}: {response.text[:2000]}")
    result = response.json()
    log_path = Path(result.get("ingestion_log") or "")
    if not log_path.exists():
        print("Nessun lavoro da fare (corpus già preparato): nessun log nuovo.")
        return
    write_report(log_path, args.out, info)


if __name__ == "__main__":
    main()
