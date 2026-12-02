from __future__ import annotations

import json
import logging
import mimetypes
import os
import re
import time
from pathlib import Path
from typing import Callable, Iterable

import docx
import pypdfium2 as pdfium
import pytesseract
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from PIL import Image

from .config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    DOCLING_FALLBACK_TO_PDFIUM,
    INGESTION_PROFILE,
    PDF_PARSER,
    SUPPORTED_EXTENSIONS,
    VISUAL_ARTIFACT_VERSION,
    VISUAL_RENDER_SCALE,
)
from .ingestion_log import IngestionLog
from .models import ChunkRecord, DocumentRecord, PageRecord
from .store import ProjectStore, file_sha256, stable_hash


MD_HEADERS = [("#", "h1"), ("##", "h2"), ("###", "h3"), ("####", "h4")]
LOGGER = logging.getLogger(__name__)


def _hidden(relative: Path) -> bool:
    return any(part.startswith(".") for part in relative.parts)


def scan_documents(root: Path) -> list[Path]:
    root = root.resolve()
    paths: list[Path] = []
    for path in root.rglob("*"):
        try:
            relative = path.relative_to(root)
            if _hidden(relative) or path.is_symlink() or not path.is_file():
                continue
            if path.suffix.casefold() in SUPPORTED_EXTENSIONS:
                paths.append(path)
        except (OSError, ValueError):
            continue
    return sorted(paths, key=lambda p: p.relative_to(root).as_posix().casefold())


def _normalise_text(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _splitter() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", "; ", " ", ""],
    )


# Unità di testo corrente che si possono fondere in un unico chunk: paragrafi,
# voci di elenco, note, formule. Tabelle, figure e pagine OCR restano chunk
# separati perché hanno una struttura propria (e un prefisso [TABELLA]/[FIGURA]).
_MERGEABLE_MODALITIES = {"text", "footnote", "formula", "code", "handwritten_text"}
# Sotto questa soglia un chunk e' quasi sempre un frammento senza contesto.
_MIN_BODY_BUDGET = 400
# Prefisso di titoli troppo lungo (es. indici marcati come titoli): si tronca.
_MAX_PREFIX_CHARS = 300


def _union_bbox(boxes: list) -> list[float] | None:
    valid = [box for box in boxes if isinstance(box, (list, tuple)) and len(box) == 4]
    if not valid:
        return None
    return [
        round(min(box[0] for box in valid), 6),
        round(min(box[1] for box in valid), 6),
        round(max(box[2] for box in valid), 6),
        round(max(box[3] for box in valid), 6),
    ]


_TABLE_SEPARATOR = re.compile(r"^\|?[\s\-:|]+\|?$")


def _split_table(text: str) -> list[str]:
    """Spezza una tabella Markdown per righe, ripetendo titolo e intestazione.

    Ogni pezzo = prefisso ([TABELLA], titolo, sezione) + riga di intestazione +
    separatore + quante più righe di dati stanno in ``CHUNK_SIZE``. I separatori
    lunghi (Docling allinea le colonne con centinaia di trattini) vengono
    accorciati. Una riga da sola più lunga del budget viene spezzata a sua volta.
    """
    lines = text.splitlines()
    first_row = next((i for i, line in enumerate(lines) if line.lstrip().startswith("|")), None)
    if first_row is None:
        return [piece.strip() for piece in _splitter().split_text(text) if piece.strip()]
    prefix = "\n".join(lines[:first_row]).strip()
    rows = [re.sub(r"-{4,}", "---", line.strip()) for line in lines[first_row:] if line.strip()]
    header: list[str] = [rows[0]]
    body = rows[1:]
    if body and _TABLE_SEPARATOR.match(body[0]):
        header.append(body.pop(0))
    head = "\n".join(part for part in [prefix, "\n".join(header)] if part)
    if not body:
        return [head]
    budget = max(_MIN_BODY_BUDGET, CHUNK_SIZE - len(head) - 2)
    pieces: list[str] = []
    current: list[str] = []
    size = 0
    for row in body:
        if len(row) > budget:
            if current:
                pieces.append(f"{head}\n" + "\n".join(current))
                current, size = [], 0
            for part in _splitter().split_text(row):
                pieces.append(f"{head}\n{part.strip()}")
            continue
        if current and size + len(row) + 1 > budget:
            pieces.append(f"{head}\n" + "\n".join(current))
            current, size = [], 0
        current.append(row)
        size += len(row) + 1
    if current:
        pieces.append(f"{head}\n" + "\n".join(current))
    return pieces


def _make_chunks(
    document_id: str,
    units: Iterable[dict],
) -> list[ChunkRecord]:
    """Trasforma le unità strutturali in chunk di circa ``CHUNK_SIZE`` caratteri.

    Regole (profilo ``structure-v5``):

    * i paragrafi consecutivi della stessa pagina e della stessa sezione vengono
      fusi finché il chunk resta entro ``CHUNK_SIZE`` (prefisso compreso);
    * i titoli (``modality == "heading"``) non diventano chunk autonomi: il
      titolo della sezione corrente viene anteposto a ogni chunk della sezione,
      così ogni chunk porta con sé il proprio contesto. Titoli consecutivi
      (es. capitolo + paragrafo) si sommano. Un titolo mai seguito da contenuto
      (es. frontespizio) diventa un chunk a sé, per non perderlo;
    * un'unità più lunga del budget viene spezzata con sovrapposizione
      ``CHUNK_OVERLAP``;
    * tabelle, figure e pagine OCR restano chunk separati; le tabelle si
      spezzano per righe e ripetono titolo e intestazione in ogni pezzo.
    """
    chunks: list[ChunkRecord] = []
    splitter = _splitter()
    headings: list[str] = []
    headings_used = True
    heading_page = None
    heading_section = ""
    group: list[dict] = []

    def emit(text: str, page, section: str, modality: str, bbox) -> None:
        text = text.strip()
        if not text:
            return
        ordinal = len(chunks)
        chunk_id = stable_hash(
            document_id,
            INGESTION_PROFILE,
            ordinal,
            page if page is not None else "",
            section,
            modality,
            bbox or "",
            text,
        )
        chunks.append(
            ChunkRecord(
                chunk_id=chunk_id,
                document_id=document_id,
                ordinal=ordinal,
                text=text,
                page=page,
                section=section,
                modality=modality,
                bbox=bbox,
            )
        )

    def prefix() -> str:
        # Se troppo lungo si tiene la parte finale: il titolo più specifico.
        return "\n".join(headings)[-_MAX_PREFIX_CHARS:].strip()

    def with_prefix(body: str) -> str:
        head = prefix()
        if head and not body.startswith(head):
            return f"{head}\n\n{body}"
        return body

    def body_budget() -> int:
        head = prefix()
        return max(_MIN_BODY_BUDGET, CHUNK_SIZE - (len(head) + 2 if head else 0))

    def flush_group() -> None:
        nonlocal headings_used
        if not group:
            return
        first = group[0]
        body = "\n\n".join(unit["text"] for unit in group)
        modalities = {unit["modality"] for unit in group}
        modality = first["modality"] if len(modalities) == 1 else "text"
        bbox = _union_bbox([unit.get("bbox") for unit in group])
        pieces = [body] if len(body) <= body_budget() else splitter.split_text(body)
        for piece in pieces:
            emit(with_prefix(piece.strip()), first["page"], first["section"], modality, bbox)
        headings_used = True
        group.clear()

    def flush_orphan_headings() -> None:
        if headings and not headings_used:
            emit("\n".join(headings), heading_page, heading_section, "heading", None)

    for unit in units:
        text = _normalise_text(str(unit.get("text", "")))
        if not text:
            continue
        page = unit.get("page")
        section = str(unit.get("section", ""))
        modality = str(unit.get("modality", "text"))
        current = {
            "text": text,
            "page": page,
            "section": section,
            "modality": modality,
            "bbox": unit.get("bbox"),
        }

        if modality == "heading":
            flush_group()
            if headings_used:
                headings = [text]
            else:
                # Titoli consecutivi (capitolo + paragrafo): si tengono gli ultimi tre.
                headings = [*headings, text][-3:]
            headings_used = False
            heading_page = page
            heading_section = section
            continue

        if modality in _MERGEABLE_MODALITIES:
            if group and (group[-1]["page"] != page or group[-1]["section"] != section):
                flush_group()
            group_len = sum(len(item["text"]) + 2 for item in group)
            if group and group_len + len(text) > body_budget():
                flush_group()
            group.append(current)
            if len(text) > body_budget():
                flush_group()
            continue

        # Tabelle, figure, OCR di pagina: chunk propri (portano già "Sezione: ...").
        flush_group()
        headings_used = True
        pieces = _split_table(text) if modality == "table" else splitter.split_text(text)
        for piece in pieces:
            emit(piece, page, section, modality, current["bbox"])

    flush_group()
    flush_orphan_headings()
    return chunks


def _extract_pdf_pdfium(path: Path, document_id: str) -> tuple[list[ChunkRecord], str]:
    units: list[dict] = []
    pdf = pdfium.PdfDocument(str(path))
    try:
        for page_index in range(len(pdf)):
            page = pdf[page_index]
            try:
                text_page = page.get_textpage()
                try:
                    text = text_page.get_text_range()
                finally:
                    text_page.close()
                modality = "text"
                if len(text.strip()) < 30:
                    try:
                        image = page.render(scale=2.0).to_pil().convert("RGB")
                        try:
                            text = pytesseract.image_to_string(image, lang="ita+eng")
                            modality = "ocr"
                        finally:
                            image.close()
                    except Exception:
                        pass
                units.append({
                    "text": text,
                    "page": page_index + 1,
                    "section": f"Pagina {page_index + 1}",
                    "modality": modality,
                    "bbox": None,
                })
            finally:
                page.close()
    finally:
        pdf.close()
    return _make_chunks(document_id, units), "pdfium+ocr-v1"


def _extract_pdf(
    path: Path,
    document_id: str,
    artifact_dir: Path,
    details: dict | None = None,
    progress: Callable[[dict], None] | None = None,
) -> tuple[list[ChunkRecord], str]:
    if PDF_PARSER == "pdfium":
        return _extract_pdf_pdfium(path, document_id)
    try:
        from .docling_parser import parse_pdf_with_docling

        units, parser, stats = parse_pdf_with_docling(
            path, document_id, artifact_dir, progress=progress
        )
        if details is not None:
            details["parser_stats"] = stats
        return _make_chunks(document_id, units), parser
    except Exception as exc:
        if not DOCLING_FALLBACK_TO_PDFIUM:
            raise
        LOGGER.exception(
            "Docling non ha elaborato %s; uso temporaneamente PDFium/OCR",
            path,
        )
        if details is not None:
            details["docling_error"] = f"{type(exc).__name__}: {exc}"[:1000]
        chunks, parser = _extract_pdf_pdfium(path, document_id)
        return chunks, f"{parser}-docling-fallback"


def _extract_docx(path: Path, document_id: str) -> tuple[list[ChunkRecord], str]:
    document = docx.Document(path)
    units: list[dict] = []
    current_section = ""
    paragraphs: list[str] = []

    def flush() -> None:
        nonlocal paragraphs
        if paragraphs:
            units.append({
                "text": "\n".join(paragraphs),
                "page": None,
                "section": current_section,
                "modality": "text",
                "bbox": None,
            })
            paragraphs = []

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style = (paragraph.style.name or "").casefold() if paragraph.style else ""
        if style.startswith("heading") or style.startswith("titolo"):
            flush()
            current_section = text
        else:
            paragraphs.append(text)
    flush()

    for table_index, table in enumerate(document.tables, start=1):
        rows: list[str] = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                rows.append(" | ".join(cells))
        if rows:
            units.append({
                "text": f"[TABELLA]\nTitolo: Tabella {table_index}\n\n" + "\n".join(rows),
                "page": None,
                "section": f"Tabella {table_index}",
                "modality": "table",
                "bbox": None,
            })
    return _make_chunks(document_id, units), "python-docx-structure-v1"


def _extract_markdown(path: Path, document_id: str) -> tuple[list[ChunkRecord], str]:
    content = path.read_text(encoding="utf-8", errors="ignore")
    units: list[dict] = []
    try:
        splitter = MarkdownHeaderTextSplitter(headers_to_split_on=MD_HEADERS, strip_headers=False)
        sections = splitter.split_text(content)
    except Exception:
        sections = []
    if sections:
        for section in sections:
            breadcrumb = " > ".join(str(value) for value in section.metadata.values() if value)
            units.append({
                "text": section.page_content,
                "page": None,
                "section": breadcrumb,
                "modality": "text",
                "bbox": None,
            })
    else:
        units.append({
            "text": content,
            "page": None,
            "section": "",
            "modality": "text",
            "bbox": None,
        })
    return _make_chunks(document_id, units), "markdown-structure-v1"


def _extract_image(path: Path, document_id: str) -> tuple[list[ChunkRecord], str]:
    text = ""
    try:
        with Image.open(path) as raw:
            text = pytesseract.image_to_string(raw.convert("RGB"), lang="ita+eng")
    except Exception:
        pass
    if not text.strip():
        text = f"Immagine: {path.name}. Il contenuto visuale richiede la pipeline multimodale."
    return _make_chunks(document_id, [{
        "text": text,
        "page": 1,
        "section": "Immagine",
        "modality": "image_ocr",
        "bbox": [0.0, 0.0, 1.0, 1.0],
    }]), "image-ocr-v1"


def extract_document(
    path: Path,
    root: Path,
    content_hash: str,
    artifact_dir: Path | None = None,
    details: dict | None = None,
    progress: Callable[[dict], None] | None = None,
) -> tuple[DocumentRecord, list[ChunkRecord]]:
    relative = path.relative_to(root).as_posix()
    document_id = stable_hash(relative)
    stat = path.stat()
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    ext = path.suffix.casefold()
    if ext == ".pdf":
        target = artifact_dir or (root / ".rag-artifacts" / document_id / content_hash[:16])
        chunks, parser = _extract_pdf(path, document_id, target, details, progress)
    elif ext == ".docx":
        chunks, parser = _extract_docx(path, document_id)
    elif ext == ".md":
        chunks, parser = _extract_markdown(path, document_id)
    elif ext in {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}:
        chunks, parser = _extract_image(path, document_id)
    else:
        content = path.read_text(encoding="utf-8", errors="ignore")
        chunks = _make_chunks(document_id, [{
            "text": content,
            "page": None,
            "section": "",
            "modality": "text",
            "bbox": None,
        }])
        parser = "plain-text-v1"
    document = DocumentRecord(
        document_id=document_id,
        relative_path=relative,
        content_hash=content_hash,
        size=stat.st_size,
        mtime_ns=stat.st_mtime_ns,
        mime_type=mime,
        parser=parser,
    )
    return document, chunks


def _chunk_length_stats(chunks: list[ChunkRecord]) -> dict:
    lengths = sorted(len(chunk.text) for chunk in chunks)
    if not lengths:
        return {"count": 0}
    middle = len(lengths) // 2
    median = lengths[middle] if len(lengths) % 2 else (lengths[middle - 1] + lengths[middle]) / 2
    return {
        "count": len(lengths),
        "min": lengths[0],
        "median": median,
        "mean": round(sum(lengths) / len(lengths), 1),
        "max": lengths[-1],
        "under_200": sum(1 for value in lengths if value < 200),
    }


_FUNCTION_WORDS = {
    "il", "lo", "la", "i", "gli", "le", "un", "una", "di", "del", "della", "dei", "delle",
    "a", "al", "alla", "ai", "da", "dal", "in", "nel", "nella", "con", "su", "per", "tra",
    "e", "o", "che", "non", "si", "è", "sono", "come", "anche", "più",
    "the", "of", "and", "to", "in", "is", "for", "on", "with", "by", "as", "be", "are",
}


def _suspect_text_chunks(chunks: list[ChunkRecord]) -> list[dict]:
    """Chunk testuali con molte parole ma quasi nessuna parola funzionale.

    Indicatore (non una misura esatta) di testo illeggibile: OCR capovolto,
    font corrotti, livelli di testo spazzatura. Le tabelle sono escluse.
    """
    suspects = []
    for chunk in chunks:
        if chunk.modality in {"table", "figure", "chart"}:
            continue
        words = re.findall(r"[^\W\d_]+", chunk.text.casefold())
        if len(words) < 25:
            continue
        ratio = sum(word in _FUNCTION_WORDS for word in words) / len(words)
        if ratio < 0.04:
            suspects.append({"chunk_id": chunk.chunk_id, "page": chunk.page, "function_word_ratio": round(ratio, 3), "preview": chunk.text[:120]})
    return suspects


def sync_corpus(store: ProjectStore, root: Path, log: IngestionLog | None = None) -> dict:
    root = root.expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Cartella progetto non valida: {root}")
    store.set_meta("root_path", str(root))
    before = {doc["relative_path"]: doc for doc in store.documents()}
    profile_changed = store.get_meta("ingestion_profile") != INGESTION_PROFILE
    files = scan_documents(root)
    processed = 0
    failed = 0
    chunk_delta = 0

    for path in files:
        relative = path.relative_to(root).as_posix()
        digest = file_sha256(path)
        previous = before.get(relative)
        requires_docling_retry = bool(
            PDF_PARSER == "docling"
            and path.suffix.casefold() == ".pdf"
            and previous
            and "docling-fallback" in str(previous.get("parser", ""))
        )
        # Il profilo globale si aggiorna solo a fine run: il profilo per
        # documento permette di riprendere una run interrotta (crash, OOM)
        # senza rielaborare i documenti già completati col profilo corrente.
        same_profile = (
            not profile_changed
            or store.get_meta(f"doc_profile:{relative}") == INGESTION_PROFILE
        )
        if (
            same_profile
            and not requires_docling_retry
            and previous
            and previous["content_hash"] == digest
            and previous["status"] == "ready"
        ):
            if log is not None:
                log.event("doc_skipped", document=relative, reason="unchanged")
            continue
        details: dict = {}
        doc_started = time.perf_counter()
        if log is not None:
            log.reset_peak()
            log.event(
                "doc_start",
                document=relative,
                size_bytes=path.stat().st_size,
                sha256=digest,
                index=files.index(path) + 1,
                total_documents=len(files),
            )

        def progress(window: dict, _relative: str = relative) -> None:
            if log is not None:
                log.event("docling_window", document=_relative, **window)

        try:
            document_id = stable_hash(relative)
            artifact_dir = store.document_artifact_dir(document_id, digest)
            document, chunks = extract_document(
                path, root, digest, artifact_dir, details=details, progress=progress
            )
            store.replace_document(document, chunks)
            store.set_meta(f"doc_profile:{relative}", INGESTION_PROFILE)
            processed += 1
            chunk_delta += len(chunks)
            if log is not None:
                seconds = time.perf_counter() - doc_started
                stats = details.get("parser_stats") or {}
                pages = stats.get("pages")
                modalities: dict[str, int] = {}
                for chunk in chunks:
                    modalities[chunk.modality] = modalities.get(chunk.modality, 0) + 1
                log.event(
                    "doc_end",
                    document=relative,
                    status="ready",
                    parser=document.parser,
                    docling_error=details.get("docling_error"),
                    seconds=round(seconds, 3),
                    pages=pages,
                    sec_per_page=round(seconds / pages, 3) if pages else None,
                    chunks=_chunk_length_stats(chunks),
                    suspect_text_chunks=_suspect_text_chunks(chunks),
                    skipped_items=stats.get("skipped_items"),
                    chunk_modalities=modalities,
                    tables=stats.get("tables"),
                    pictures=stats.get("pictures"),
                    adaptive_ocr_pages=stats.get("adaptive_ocr_pages"),
                    visual_elements=stats.get("visual_elements"),
                    windows=stats.get("windows"),
                    failed_windows=stats.get("failed_windows"),
                    docling_seconds=stats.get("docling_seconds"),
                    postprocess_seconds=stats.get("postprocess_seconds"),
                    docling_stage_seconds=stats.get("docling_stage_seconds"),
                    peak_rss_mb=log.peak_mb(),
                )
        except Exception as exc:
            stat = path.stat()
            failed_doc = DocumentRecord(
                document_id=stable_hash(relative),
                relative_path=relative,
                content_hash=digest,
                size=stat.st_size,
                mtime_ns=stat.st_mtime_ns,
                mime_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream",
                parser="failed",
                status="failed",
                error=str(exc)[:1000],
            )
            store.replace_document(failed_doc, [])
            failed += 1
            if log is not None:
                log.event(
                    "doc_end",
                    document=relative,
                    status="failed",
                    error=f"{type(exc).__name__}: {exc}"[:1000],
                    seconds=round(time.perf_counter() - doc_started, 3),
                    peak_rss_mb=log.peak_mb(),
                )

    relative_paths = {path.relative_to(root).as_posix() for path in files}
    removed = store.remove_documents_not_in(relative_paths)
    # Il parser effettivo fa parte dello snapshot: un documento elaborato col
    # fallback PDFium non può condividere gli indici con lo stesso file poi
    # convertito correttamente da Docling.
    document_states = sorted(
        (
            str(document["relative_path"]),
            str(document["content_hash"]),
            str(document["parser"]),
            str(document["status"]),
        )
        for document in store.documents()
    )
    corpus_version = stable_hash(
        INGESTION_PROFILE,
        *[":".join(state) for state in document_states],
    )
    store.set_meta("corpus_version", corpus_version)
    store.set_meta("ingestion_profile", INGESTION_PROFILE)
    store.set_artifact(
        "text",
        corpus_version,
        "ready" if failed == 0 else "degraded",
        {
            "documents": len(files),
            "chunks": len(store.chunks()),
            "failed_documents": failed,
            "profile": INGESTION_PROFILE,
        },
    )
    parser_counts: dict[str, int] = {}
    for document in store.documents():
        parser = str(document["parser"])
        parser_counts[parser] = parser_counts.get(parser, 0) + 1
    modality_counts: dict[str, int] = {}
    all_chunks = store.chunks()
    for chunk in all_chunks:
        modality = str(chunk["modality"])
        modality_counts[modality] = modality_counts.get(modality, 0) + 1
    return {
        "corpus_version": corpus_version,
        "documents": len(files),
        "processed": processed,
        "removed": removed,
        "failed": failed,
        "new_chunks": chunk_delta,
        "total_chunks": len(all_chunks),
        "profile_changed": profile_changed,
        "parsers": parser_counts,
        "modalities": modality_counts,
    }


def _atomic_save_jpeg(image: Image.Image, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_name(f".{destination.name}.{os.getpid()}.tmp")
    try:
        converted = image.convert("RGB")
        try:
            converted.save(tmp, format="JPEG", quality=88, optimize=True)
        finally:
            converted.close()
        os.replace(tmp, destination)
    finally:
        if tmp.exists():
            tmp.unlink()


def build_visual_pages(store: ProjectStore) -> dict:
    corpus_version = store.get_meta("corpus_version")
    if not corpus_version:
        raise RuntimeError("Eseguire prima l'ingestion testuale")
    fingerprint = stable_hash(corpus_version, VISUAL_ARTIFACT_VERSION, VISUAL_RENDER_SCALE)
    artifact = store.artifact("visual_pages")
    if artifact and artifact["fingerprint"] == fingerprint and artifact["status"] == "ready":
        return {"rebuilt": False, **artifact["metadata"]}

    root = store.root_path
    snapshot_dir = store.index_dir / "visual" / "pages" / corpus_version[:16]
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    pages: list[PageRecord] = []

    for document in store.documents():
        if document["status"] != "ready":
            continue
        source = root / document["relative_path"]
        ext = source.suffix.casefold()
        if ext == ".pdf":
            artifact_dir = store.document_artifact_dir(
                document["document_id"], document["content_hash"]
            )
            manifest_path = artifact_dir / "visual_manifest.json"
            manifest_elements: list[dict] = []
            if manifest_path.exists():
                try:
                    manifest_elements = json.loads(
                        manifest_path.read_text(encoding="utf-8")
                    ).get("elements", [])
                except Exception:
                    manifest_elements = []
            for element in manifest_elements:
                image_path = Path(str(element.get("image_path", "")))
                if not image_path.exists():
                    continue
                pages.append(
                    PageRecord(
                        page_id=str(element["visual_id"]),
                        document_id=document["document_id"],
                        page=int(element["page"]),
                        image_path=str(image_path),
                        content_hash=str(element["content_hash"]),
                        width=int(element["width"]),
                        height=int(element["height"]),
                        element_type=str(element.get("element_type", "page")),
                        bbox=element.get("bbox"),
                        text=str(element.get("text", "")),
                        section=str(element.get("section", "")),
                    )
                )
            if any(
                record.document_id == document["document_id"] and record.element_type == "page"
                for record in pages
            ):
                continue
            pdf = pdfium.PdfDocument(str(source))
            try:
                for page_index in range(len(pdf)):
                    page = pdf[page_index]
                    try:
                        image = page.render(scale=VISUAL_RENDER_SCALE).to_pil().convert("RGB")
                        try:
                            destination = snapshot_dir / f"{document['document_id'][:16]}-p{page_index + 1:05d}.jpg"
                            _atomic_save_jpeg(image, destination)
                            digest = file_sha256(destination)
                            pages.append(
                                PageRecord(
                                    page_id=stable_hash(document["document_id"], page_index + 1, digest),
                                    document_id=document["document_id"],
                                    page=page_index + 1,
                                    image_path=str(destination),
                                    content_hash=digest,
                                    width=image.width,
                                    height=image.height,
                                )
                            )
                        finally:
                            image.close()
                    finally:
                        page.close()
            finally:
                pdf.close()
        elif ext in {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}:
            with Image.open(source) as raw:
                image = raw.convert("RGB")
                try:
                    image.thumbnail((1800, 1800))
                    destination = snapshot_dir / f"{document['document_id'][:16]}-p00001.jpg"
                    _atomic_save_jpeg(image, destination)
                    digest = file_sha256(destination)
                    pages.append(
                        PageRecord(
                            page_id=stable_hash(document["document_id"], 1, digest),
                            document_id=document["document_id"],
                            page=1,
                            image_path=str(destination),
                            content_hash=digest,
                            width=image.width,
                            height=image.height,
                        )
                    )
                finally:
                    image.close()

    store.replace_visual_pages(pages)
    page_count = sum(1 for page in pages if page.element_type == "page")
    region_count = len(pages) - page_count
    metadata = {
        "pages": page_count,
        "regions": region_count,
        "elements": len(pages),
        "snapshot": corpus_version,
        "render_scale": VISUAL_RENDER_SCALE,
        "backend": "docling-regions+pdfium-pages",
        "built_at": time.time(),
    }
    store.set_artifact("visual_pages", fingerprint, "ready", metadata)
    return {"rebuilt": True, **metadata}
