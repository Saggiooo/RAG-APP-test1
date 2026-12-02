from __future__ import annotations

import csv
import gc
import logging
import os
import re
import shutil
import tempfile
import threading
import time
from importlib.metadata import version
from pathlib import Path
from typing import Any, Callable

import pytesseract
from PIL import Image

from .config import DOCLING_PAGE_WINDOW
from .store import atomic_write_json, file_sha256, stable_hash


LOGGER = logging.getLogger(__name__)
_CONVERTER = None
_CONVERTER_LOCK = threading.RLock()

_PAGE_BREAK = "\n\n<!-- page-break -->\n\n"

_TEXTUAL_MODALITIES = {
    "heading",
    "text",
    "formula",
    "code",
    "footnote",
    "handwritten_text",
}


# Confidenza minima perché la rotazione stimata da Tesseract (OSD) venga applicata
# a un ritaglio OCR. Docling 2.125 la applica sempre: su ritagli piccoli di pagine
# dritte la stima e' spesso sbagliata (180 gradi) e produce testo capovolto senza
# senso (osservato sulla Gazzetta Ufficiale 1945, pagina 4).
OSD_MIN_CONFIDENCE = float(os.getenv("OCR_OSD_MIN_CONFIDENCE", "5.0"))


def _install_osd_guard() -> bool:
    """Applica la rotazione OSD di Docling solo se la confidenza e' alta."""
    try:
        from docling.models.stages.ocr import tesseract_ocr_cli_model as module
    except Exception:  # struttura diversa in altre versioni di Docling
        LOGGER.warning("OSD guard non installata: modulo Tesseract CLI di Docling non trovato")
        return False
    original = getattr(module, "_parse_orientation", None)
    if original is None or getattr(original, "_rag_osd_guard", False):
        return original is not None

    def guarded(df_osd):
        try:
            mask = df_osd["key"].to_numpy() == "Orientation confidence"
            confidence = float(df_osd["value"].to_numpy()[mask][0])
        except Exception:
            confidence = 0.0
        orientation = original(df_osd)
        if orientation and confidence < OSD_MIN_CONFIDENCE:
            return 0
        return orientation

    guarded._rag_osd_guard = True  # type: ignore[attr-defined]
    module._parse_orientation = guarded
    return True


def _converter():
    """Crea una sola pipeline Docling per processo.

    Il parser usa modelli specializzati per layout e tabelle; il VLM generativo
    resta separato e viene invocato solo a query-time sulle regioni recuperate.
    """
    global _CONVERTER
    with _CONVERTER_LOCK:
        if _CONVERTER is not None:
            return _CONVERTER

        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import (
            PdfPipelineOptions,
            TableFormerMode,
            TesseractCliOcrOptions,
        )
        from docling.document_converter import DocumentConverter, PdfFormatOption

        from docling.datamodel.settings import settings as docling_settings

        # Tempi per fase (layout, OCR, tabelle...) registrati nel log di ingestion.
        docling_settings.debug.profile_pipeline_timings = True

        _install_osd_guard()

        options = PdfPipelineOptions()
        options.do_ocr = True
        options.ocr_options = TesseractCliOcrOptions(
            lang=["ita", "eng"],
            force_full_page_ocr=False,
        )
        options.do_table_structure = True
        options.table_structure_options.mode = TableFormerMode.ACCURATE
        options.table_structure_options.do_cell_matching = True
        options.generate_page_images = True
        options.generate_picture_images = True
        options.images_scale = 2.0
        _CONVERTER = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
        )
        return _CONVERTER


def _atomic_write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _save_jpeg(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    os.close(fd)
    try:
        converted = image.convert("RGB")
        try:
            converted.save(tmp_name, format="JPEG", quality=90, optimize=True)
        finally:
            converted.close()
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _without_embedded_images(value: Any) -> Any:
    """Mantiene la struttura canonica senza duplicare i JPEG come base64."""
    if isinstance(value, dict):
        return {key: _without_embedded_images(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_without_embedded_images(item) for item in value]
    if isinstance(value, str) and value.startswith("data:image/"):
        return "<stored-as-external-artifact>"
    return value


def _location(item: Any, document: Any) -> tuple[int | None, list[float] | None]:
    provenance = getattr(item, "prov", None) or []
    if not provenance:
        return None, None
    prov = provenance[0]
    page_no = int(prov.page_no)
    try:
        page_size = document.pages[page_no].size
        bbox = prov.bbox.to_top_left_origin(page_size.height)
        normalised = [
            float(bbox.l) / float(page_size.width),
            float(bbox.t) / float(page_size.height),
            float(bbox.r) / float(page_size.width),
            float(bbox.b) / float(page_size.height),
        ]
        return page_no, [round(max(0.0, min(1.0, value)), 6) for value in normalised]
    except Exception:
        return page_no, None


def _caption(item: Any, document: Any) -> str:
    try:
        return str(item.caption_text(document) or "").strip()
    except Exception:
        return ""


def _text_quality(text: str) -> dict[str, float | int]:
    """Stima se il text layer contiene linguaggio naturale leggibile.

    Alcuni PDF esportati con font custom espongono caratteri formalmente
    estraibili ma semanticamente corrotti (per esempio sequenze di ``! # $``).
    In quel caso Docling non forza l'OCR perché vede comunque un text layer.
    """
    compact = "".join(character for character in text if not character.isspace())
    if not compact:
        return {"characters": 0, "alpha_ratio": 0.0, "symbol_ratio": 0.0, "words": 0}
    letters = sum(character.isalpha() for character in compact)
    symbols = sum(not character.isalnum() for character in compact)
    words = len(re.findall(r"[^\W\d_]{3,}", text, flags=re.UNICODE))
    return {
        "characters": len(compact),
        "alpha_ratio": round(letters / len(compact), 4),
        "symbol_ratio": round(symbols / len(compact), 4),
        "words": words,
    }


def _quality_score(quality: dict[str, float | int]) -> float:
    length_component = min(1.0, float(quality["characters"]) / 120.0)
    word_component = min(1.0, float(quality["words"]) / 12.0)
    alpha_component = min(1.0, float(quality["alpha_ratio"]) / 0.6)
    symbol_penalty = max(0.0, float(quality["symbol_ratio"]) - 0.35)
    return 0.25 * length_component + 0.35 * word_component + 0.4 * alpha_component - symbol_penalty


def _needs_adaptive_ocr(quality: dict[str, float | int]) -> bool:
    return bool(
        int(quality["characters"]) < 40
        or int(quality["words"]) < 3
        or float(quality["alpha_ratio"]) < 0.28
        or float(quality["symbol_ratio"]) > 0.5
    )


def _page_ocr(image_path: Path) -> str:
    with Image.open(image_path) as raw:
        image = raw.convert("RGB")
        try:
            try:
                return pytesseract.image_to_string(
                    image,
                    lang="ita+eng",
                    config="--psm 6",
                ).strip()
            except pytesseract.TesseractError:
                return pytesseract.image_to_string(
                    image,
                    lang="eng",
                    config="--psm 6",
                ).strip()
        finally:
            image.close()


def _table_payload(table: Any, document: Any) -> tuple[str, str, list[str], list[list[str]]]:
    markdown = str(table.export_to_markdown(document) or "").strip()
    html = str(table.export_to_html(document) or "").strip()
    frame = table.export_to_dataframe(document)
    columns = [str(value) for value in frame.columns]
    rows = [
        ["" if value is None else str(value) for value in row]
        for row in frame.itertuples(index=False, name=None)
    ]
    return markdown, html, columns, rows


def _figure_signature(text: str) -> str:
    """Testo di una figura senza la riga "Sezione:", normalizzato."""
    lines = [line for line in text.splitlines() if not line.startswith("Sezione:")]
    return re.sub(r"\s+", " ", " ".join(lines)).strip().casefold()


def _drop_repeated_figures(
    units: list[dict[str, Any]], visual: list[dict[str, Any]], min_pages: int = 3
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """Scarta figure identiche ripetute su molte pagine (loghi d'intestazione).

    Un logo con OCR "UNIVERSITÀ DEGLI STUDI DI BRESCIA" su tutte le 28 pagine
    produrrebbe 28 chunk uguali senza contenuto informativo, e 28 ritagli che
    inquinano il recupero visuale.
    """
    pages_by_signature: dict[str, set] = {}
    for unit in units:
        if unit.get("modality") in {"figure", "chart"}:
            signature = _figure_signature(str(unit.get("text", "")))
            pages_by_signature.setdefault(signature, set()).add(unit.get("page"))
    repeated = {sig for sig, pages in pages_by_signature.items() if sig and len(pages) >= min_pages}
    if not repeated:
        return units, visual, 0
    kept_units = [
        unit for unit in units
        if not (unit.get("modality") in {"figure", "chart"}
                and _figure_signature(str(unit.get("text", ""))) in repeated)
    ]
    kept_visual = [
        element for element in visual
        if not (element.get("element_type") in {"figure", "chart"}
                and _figure_signature(str(element.get("text", ""))) in repeated)
    ]
    return kept_units, kept_visual, len(units) - len(kept_units)


def _release_freed_memory() -> None:
    """Restituisce al sistema la memoria liberata (glibc ``malloc_trim``).

    Senza questa chiamata l'RSS cresceva di ~10 MB per pagina dentro un PDF
    lungo (frammentazione delle arene glibc con immagini PIL/torch) fino
    all'OOM del container a ~5,9 GB sulla guida LibreOffice (515 pagine).
    """
    try:
        import ctypes

        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass


def _pdf_page_count(path: Path) -> int:
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(str(path))
    try:
        return len(pdf)
    finally:
        pdf.close()


def parse_pdf_with_docling(
    path: Path,
    document_id: str,
    artifact_dir: Path,
    progress: Callable[[dict[str, Any]], None] | None = None,
) -> tuple[list[dict[str, Any]], str, dict[str, Any]]:
    """Converte un PDF in blocchi semantici e artifact visuali versionati.

    Il PDF viene convertito a finestre di ``DOCLING_PAGE_WINDOW`` pagine: Docling
    tiene in memoria tutte le immagini di pagina della conversione corrente
    (circa 250 MB per pagina a ``images_scale=2``), quindi convertire un PDF di
    centinaia di pagine in un colpo solo esaurisce la RAM del container.
    Titoli, sezione corrente e contatori proseguono da una finestra all'altra.
    ``progress`` riceve un riepilogo per ogni finestra (tempi Docling per fase).
    """
    total_pages = _pdf_page_count(path)
    window = max(1, DOCLING_PAGE_WINDOW)
    # La cartella dipende solo dal contenuto del file: si svuota per non
    # mescolare artifact di un profilo di ingestion precedente.
    if artifact_dir.exists():
        shutil.rmtree(artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    tables_dir = artifact_dir / "tables"
    figures_dir = artifact_dir / "figures"
    pages_dir = artifact_dir / "pages"
    canonical_dir = artifact_dir / "canonical"
    for directory in (tables_dir, figures_dir, pages_dir, canonical_dir):
        directory.mkdir(exist_ok=True)

    units: list[dict[str, Any]] = []
    visual: list[dict[str, Any]] = []
    page_images: dict[int, Path] = {}
    markdown_parts: list[str] = []
    stage_seconds: dict[str, float] = {}
    windows: list[dict[str, Any]] = []
    current_section = ""
    table_count = picture_count = 0
    # Elementi Docling non trasformati in testo, per etichetta (audit nel log).
    skipped_items: dict[str, int] = {}
    conversion_started = time.perf_counter()

    for first_page in range(1, total_pages + 1, window):
        last_page = min(total_pages, first_page + window - 1)
        window_started = time.perf_counter()
        result = _converter().convert(path, page_range=(first_page, last_page))
        convert_sec = time.perf_counter() - window_started
        document = result.document
        window_stages = {
            str(name): round(float(sum(item.times)), 4)
            for name, item in (getattr(result, "timings", None) or {}).items()
        }
        for name, seconds in window_stages.items():
            stage_seconds[name] = round(stage_seconds.get(name, 0.0) + seconds, 4)
        atomic_write_json(
            canonical_dir / f"pages-{first_page:05d}-{last_page:05d}.json",
            _without_embedded_images(document.export_to_dict()),
        )
        markdown_parts.append(
            document.export_to_markdown(page_break_placeholder=_PAGE_BREAK)
        )
        # Le didascalie sono già incluse nel testo di tabelle e figure: non
        # vanno ripetute come paragrafi autonomi.
        caption_refs = {
            str(getattr(ref, "cref", ""))
            for element in [*document.tables, *document.pictures]
            for ref in (getattr(element, "captions", None) or [])
        }
        # Le immagini pagina servono sia per la preview sia per il retrieval visuale.
        for page_no, page in sorted(document.pages.items()):
            image_ref = getattr(page, "image", None)
            image = getattr(image_ref, "pil_image", None) if image_ref else None
            if image is None:
                continue
            destination = pages_dir / f"page-{int(page_no):05d}.jpg"
            _save_jpeg(image, destination)
            page_images[int(page_no)] = destination
            digest = file_sha256(destination)
            visual.append(
                {
                    "visual_id": stable_hash(document_id, page_no, "page", digest),
                    "page": int(page_no),
                    "element_type": "page",
                    "image_path": str(destination),
                    "content_hash": digest,
                    "width": int(image.width),
                    "height": int(image.height),
                    "bbox": [0.0, 0.0, 1.0, 1.0],
                    "text": "",
                    "section": "",
                }
            )

        ignored = {"page_header", "page_footer"}
        heading_labels = {"title", "section_header"}
        text_labels = {
            "text",
            "paragraph",
            "list_item",
            "footnote",
            "formula",
            "code",
            "caption",
            "document_index",
            "key_value_region",
            "form",
            "handwritten_text",
        }

        for item, _level in document.iterate_items():
            label = str(getattr(getattr(item, "label", ""), "value", getattr(item, "label", "")))
            if label in ignored:
                skipped_items[label] = skipped_items.get(label, 0) + 1
                continue
            page_no, bbox = _location(item, document)
            # La sezione prosegue oltre il cambio pagina: un paragrafo a pagina 12
            # appartiene ancora al titolo di pagina 11.

            if label in heading_labels:
                text = str(getattr(item, "text", "") or "").strip()
                if text:
                    current_section = text
                    units.append(
                        {
                            "text": text,
                            "page": page_no,
                            "section": current_section,
                            "modality": "heading",
                            "bbox": bbox,
                        }
                    )
                continue

            # Gli indici (sommari) che Docling riconosce come tabelle hanno label
            # "document_index" ma nessun campo testo: vanno trattati come tabelle,
            # altrimenti verrebbero scartati in silenzio.
            is_table = label == "table" or (
                label == "document_index" and hasattr(item, "export_to_dataframe")
            )
            if is_table:
                table_count += 1
                caption = _caption(item, document)
                markdown, html, columns, rows = _table_payload(item, document)
                stem = f"table-{table_count:04d}-p{page_no or 0:05d}"
                _atomic_write_text(tables_dir / f"{stem}.md", markdown)
                _atomic_write_text(tables_dir / f"{stem}.html", html)
                _atomic_write_text(
                    tables_dir / f"{stem}.csv",
                    _csv_text(columns, rows),
                )
                atomic_write_json(
                    tables_dir / f"{stem}.json",
                    {"caption": caption, "columns": columns, "rows": rows, "bbox": bbox},
                )
                prefix = "[TABELLA]"
                if caption:
                    prefix += f"\nTitolo: {caption}"
                if current_section:
                    prefix += f"\nSezione: {current_section}"
                units.append(
                    {
                        "text": f"{prefix}\n\n{markdown}".strip(),
                        "page": page_no,
                        "section": caption or current_section,
                        "modality": "table",
                        "bbox": bbox,
                    }
                )
                try:
                    image = item.get_image(document)
                    if image is not None:
                        destination = tables_dir / f"{stem}.jpg"
                        _save_jpeg(image, destination)
                        digest = file_sha256(destination)
                        visual.append(
                            {
                                "visual_id": stable_hash(document_id, page_no, "table", table_count, digest),
                                "page": page_no or 1,
                                "element_type": "table",
                                "image_path": str(destination),
                                "content_hash": digest,
                                "width": int(image.width),
                                "height": int(image.height),
                                "bbox": bbox,
                                "text": f"{prefix}\n\n{markdown}".strip(),
                                "section": caption or current_section,
                            }
                        )
                except Exception as exc:
                    LOGGER.warning("Impossibile salvare il crop della tabella %s: %s", stem, exc)
                continue

            if label in {"picture", "chart"}:
                picture_count += 1
                caption = _caption(item, document)
                stem = f"figure-{picture_count:04d}-p{page_no or 0:05d}"
                ocr_text = ""
                destination: Path | None = None
                image = None
                try:
                    image = item.get_image(document)
                    if image is not None:
                        destination = figures_dir / f"{stem}.jpg"
                        _save_jpeg(image, destination)
                        if image.width * image.height >= 20_000:
                            converted = image.convert("RGB")
                            try:
                                ocr_text = pytesseract.image_to_string(
                                    converted, lang="ita+eng"
                                ).strip()
                            finally:
                                converted.close()
                except Exception as exc:
                    LOGGER.warning("Impossibile estrarre la figura %s: %s", stem, exc)
                description = "[GRAFICO]" if label == "chart" else "[FIGURA]"
                if caption:
                    description += f"\nDidascalia: {caption}"
                if ocr_text:
                    description += f"\nTesto OCR: {ocr_text}"
                if current_section:
                    description += f"\nSezione: {current_section}"
                if caption or ocr_text:
                    units.append(
                        {
                            "text": description,
                            "page": page_no,
                            "section": caption or current_section,
                            "modality": "chart" if label == "chart" else "figure",
                            "bbox": bbox,
                        }
                    )
                if destination is not None and image is not None:
                    digest = file_sha256(destination)
                    visual.append(
                        {
                            "visual_id": stable_hash(document_id, page_no, label, picture_count, digest),
                            "page": page_no or 1,
                            "element_type": "chart" if label == "chart" else "figure",
                            "image_path": str(destination),
                            "content_hash": digest,
                            "width": int(image.width),
                            "height": int(image.height),
                            "bbox": bbox,
                            "text": description,
                            "section": caption or current_section,
                        }
                    )
                continue

            if label == "caption" and str(getattr(item, "self_ref", "")) in caption_refs:
                skipped_items["caption_of_table_or_figure"] = skipped_items.get("caption_of_table_or_figure", 0) + 1
                continue
            if label in text_labels or hasattr(item, "text"):
                text = str(getattr(item, "text", "") or "").strip()
                if text:
                    modality = label if label in {"formula", "code", "footnote", "handwritten_text"} else "text"
                    units.append(
                        {
                            "text": text,
                            "page": page_no,
                            "section": current_section,
                            "modality": modality,
                            "bbox": bbox,
                        }
                    )
                else:
                    skipped_items[f"{label}_without_text"] = skipped_items.get(f"{label}_without_text", 0) + 1
            else:
                skipped_items[label or "unknown"] = skipped_items.get(label or "unknown", 0) + 1

        window_info = {
            "pages": [first_page, last_page],
            "page_count": len(document.pages),
            "status": str(getattr(getattr(result, "status", ""), "value", getattr(result, "status", ""))),
            "errors": len(getattr(result, "errors", None) or []),
            "seconds": round(time.perf_counter() - window_started, 3),
            "convert_seconds": round(convert_sec, 3),
            "docling_stage_seconds": window_stages,
        }
        windows.append(window_info)
        backend = getattr(getattr(result, "input", None), "_backend", None)
        if backend is not None and hasattr(backend, "unload"):
            try:
                backend.unload()
            except Exception:
                pass
        del result, document, backend
        gc.collect()
        _release_freed_memory()
        if progress is not None:
            progress({**window_info, "total_pages": total_pages})

    _atomic_write_text(artifact_dir / "document.md", _PAGE_BREAK.join(markdown_parts))
    conversion_sec = time.perf_counter() - conversion_started
    postprocess_started = time.perf_counter()

    units, visual, decorative = _drop_repeated_figures(units, visual)
    if decorative:
        skipped_items["repeated_figure"] = decorative

    quality_report: list[dict[str, Any]] = []
    adaptive_ocr_pages = 0
    for page_no, image_path in page_images.items():
        # Anche le tabelle contano come testo leggibile: una pagina fatta solo
        # di una tabella ben estratta non deve finire all'OCR (duplicherebbe i dati).
        page_text = "\n".join(
            str(unit["text"])
            for unit in units
            if unit.get("page") == page_no
            and unit.get("modality") in {*_TEXTUAL_MODALITIES, "table"}
        )
        extracted_quality = _text_quality(page_text)
        report: dict[str, Any] = {
            "page": page_no,
            "extracted": extracted_quality,
            "adaptive_ocr": False,
            "replaced_text_layer": False,
        }
        if _needs_adaptive_ocr(extracted_quality):
            try:
                ocr_text = _page_ocr(image_path)
                ocr_quality = _text_quality(ocr_text)
                report["ocr"] = ocr_quality
                if ocr_text and _quality_score(ocr_quality) > _quality_score(extracted_quality) + 0.12:
                    units = [
                        unit
                        for unit in units
                        if not (
                            unit.get("page") == page_no
                            and unit.get("modality") in _TEXTUAL_MODALITIES
                        )
                    ]
                    units.append(
                        {
                            "text": ocr_text,
                            "page": page_no,
                            "section": f"OCR pagina {page_no}",
                            "modality": "ocr",
                            "bbox": [0.0, 0.0, 1.0, 1.0],
                        }
                    )
                    adaptive_ocr_pages += 1
                    report["adaptive_ocr"] = True
                    report["replaced_text_layer"] = bool(page_text.strip())
            except Exception as exc:
                report["error"] = str(exc)[:500]
                LOGGER.warning("OCR adattivo fallito per %s pagina %s: %s", path, page_no, exc)
        quality_report.append(report)

    atomic_write_json(artifact_dir / "ocr_quality.json", quality_report)
    manifest = {
        "document_id": document_id,
        "source": path.name,
        "parser": f"docling-{version('docling')}",
        "elements": visual,
    }
    atomic_write_json(artifact_dir / "visual_manifest.json", manifest)
    stats = {
        "pages": total_pages,
        "page_window": window,
        "windows": len(windows),
        "failed_windows": sum(1 for item in windows if item["status"] not in {"success", "ConversionStatus.SUCCESS"}),
        "docling_seconds": round(conversion_sec, 3),
        "postprocess_seconds": round(time.perf_counter() - postprocess_started, 3),
        "docling_stage_seconds": stage_seconds,
        "window_log": windows,
        "skipped_items": skipped_items,
        "text_units": len(units),
        "tables": table_count,
        "pictures": picture_count,
        "adaptive_ocr_pages": adaptive_ocr_pages,
        "visual_elements": len(visual),
        "artifact_dir": str(artifact_dir),
    }
    atomic_write_json(artifact_dir / "stats.json", stats)
    return units, manifest["parser"], stats


def _csv_text(columns: list[str], rows: list[list[str]]) -> str:
    """Serializza CSV senza dipendere dai dettagli interni di pandas."""
    import io

    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(columns)
    writer.writerows(rows)
    return stream.getvalue()
