"""Test del chunking strutturale (profilo structure-v5) e del log di ingestion."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TEMP_DATA = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = str(Path(TEMP_DATA.name) / "rag-data")
os.environ["PDF_PARSER"] = "pdfium"
os.environ["CHUNK_SIZE"] = "1000"
os.environ["CHUNK_OVERLAP"] = "200"
PIPELINE_PROVIDER = Path(__file__).resolve().parents[1] / "rag_providers" / "pipeline_rag"
sys.path.insert(0, str(PIPELINE_PROVIDER))

from rag_engine.engine import RagEngine  # noqa: E402
from rag_engine.ingestion import _make_chunks  # noqa: E402


def unit(text, page=1, section="", modality="text", bbox=None):
    return {"text": text, "page": page, "section": section, "modality": modality, "bbox": bbox}


def paragraph(n: int, length: int = 180) -> str:
    return (f"Paragrafo {n}. " + "parola " * length)[:length]


class ChunkingTest(unittest.TestCase):
    def test_short_paragraphs_of_same_section_are_merged(self):
        units = [unit("Capitolo 1", section="Capitolo 1", modality="heading")]
        units += [unit(paragraph(i), section="Capitolo 1") for i in range(4)]
        chunks = _make_chunks("doc", units)
        self.assertEqual(len(chunks), 1)
        self.assertTrue(chunks[0].text.startswith("Capitolo 1\n\n"))
        for i in range(4):
            self.assertIn(f"Paragrafo {i}.", chunks[0].text)

    def test_every_chunk_of_a_section_carries_its_heading(self):
        units = [unit("Art. 5 - Requisiti", section="Art. 5 - Requisiti", modality="heading")]
        units += [unit(paragraph(i, 300), section="Art. 5 - Requisiti") for i in range(10)]
        chunks = _make_chunks("doc", units)
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertTrue(chunk.text.startswith("Art. 5 - Requisiti\n\n"))
            self.assertLessEqual(len(chunk.text), 1000)

    def test_no_heading_only_chunks_when_heading_has_body(self):
        units = [
            unit("Titolo A", section="Titolo A", modality="heading"),
            unit(paragraph(1), section="Titolo A"),
            unit("Titolo B", section="Titolo B", modality="heading"),
            unit(paragraph(2), section="Titolo B"),
        ]
        chunks = _make_chunks("doc", units)
        self.assertEqual([c.modality for c in chunks], ["text", "text"])
        self.assertTrue(chunks[1].text.startswith("Titolo B"))
        self.assertNotIn("Paragrafo 1.", chunks[1].text)

    def test_consecutive_headings_are_stacked(self):
        units = [
            unit("Capitolo 3", section="Capitolo 3", modality="heading"),
            unit("3.1 Ambito", section="3.1 Ambito", modality="heading"),
            unit(paragraph(1), section="3.1 Ambito"),
        ]
        chunks = _make_chunks("doc", units)
        self.assertEqual(len(chunks), 1)
        self.assertTrue(chunks[0].text.startswith("Capitolo 3\n3.1 Ambito\n\n"))

    def test_orphan_heading_is_kept(self):
        chunks = _make_chunks("doc", [unit("Frontespizio", section="Frontespizio", modality="heading")])
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].modality, "heading")

    def test_paragraphs_on_different_pages_are_not_merged(self):
        units = [unit(paragraph(1), page=1, section="S"), unit(paragraph(2), page=2, section="S")]
        chunks = _make_chunks("doc", units)
        self.assertEqual([c.page for c in chunks], [1, 2])

    def test_tables_stay_separate_and_repeat_their_header_when_split(self):
        rows = "\n".join(f"| riga {i} | {i * 10} |" for i in range(120))
        table = "[TABELLA]\nTitolo: Tabella 1\n\n| voce | valore |\n|---|---|\n" + rows
        units = [unit(paragraph(1), section="S"), unit(table, section="S", modality="table")]
        chunks = _make_chunks("doc", units)
        self.assertEqual(chunks[0].modality, "text")
        table_chunks = [c for c in chunks if c.modality == "table"]
        self.assertGreater(len(table_chunks), 1)
        for chunk in table_chunks:
            self.assertTrue(chunk.text.startswith("[TABELLA]\nTitolo: Tabella 1"))
            self.assertIn("| voce | valore |", chunk.text)
            self.assertIn("| riga", chunk.text)  # nessun pezzo con la sola intestazione
            self.assertLessEqual(len(chunk.text), 1000)
        all_rows = "".join(c.text for c in table_chunks)
        for i in range(120):
            self.assertIn(f"| riga {i} |", all_rows)

    def test_long_table_separators_are_shortened(self):
        table = "[TABELLA]\n\n| a | b |\n|" + "-" * 400 + "|" + "-" * 300 + "|\n| 1 | 2 |"
        chunks = _make_chunks("doc", [unit(table, modality="table")])
        self.assertEqual(len(chunks), 1)
        self.assertNotIn("----", chunks[0].text)

    def test_long_single_unit_is_split_with_prefix(self):
        units = [
            unit("Sezione lunga", section="Sezione lunga", modality="heading"),
            unit(paragraph(1, 3000), section="Sezione lunga"),
        ]
        chunks = _make_chunks("doc", units)
        self.assertGreater(len(chunks), 2)
        for chunk in chunks:
            self.assertTrue(chunk.text.startswith("Sezione lunga\n\n"))

    def test_merged_bbox_is_union(self):
        units = [
            unit("primo", section="S", bbox=[0.1, 0.1, 0.5, 0.2]),
            unit("secondo", section="S", bbox=[0.2, 0.3, 0.9, 0.4]),
        ]
        chunks = _make_chunks("doc", units)
        self.assertEqual(chunks[0].bbox, [0.1, 0.1, 0.9, 0.4])

    def test_chunk_ids_are_deterministic_and_unique(self):
        units = [unit(paragraph(i, 400), section="S") for i in range(6)]
        first = [c.chunk_id for c in _make_chunks("doc", units)]
        second = [c.chunk_id for c in _make_chunks("doc", units)]
        self.assertEqual(first, second)
        self.assertEqual(len(first), len(set(first)))


class DoclingGuardsTest(unittest.TestCase):
    def test_repeated_logo_figures_are_dropped(self):
        from rag_engine.docling_parser import _drop_repeated_figures

        logo = "[FIGURA]\nTesto OCR: UNIVERSITÀ DEGLI STUDI\nSezione: Art. {n}"
        units = [unit(logo.format(n=n), page=n, modality="figure") for n in range(1, 5)]
        units.append(unit("[GRAFICO]\nDidascalia: Andamento PIL", page=2, modality="chart"))
        units.append(unit(paragraph(1), page=1))
        visual = [{"element_type": "figure", "text": logo.format(n=n)} for n in range(1, 5)]
        visual.append({"element_type": "page", "text": ""})
        kept, kept_visual, dropped = _drop_repeated_figures(units, visual)
        self.assertEqual(dropped, 4)
        self.assertEqual([u["modality"] for u in kept], ["chart", "text"])
        self.assertEqual([v["element_type"] for v in kept_visual], ["page"])

    def test_osd_rotation_needs_confidence(self):
        import pandas as pd
        from rag_engine import docling_parser

        if not docling_parser._install_osd_guard():
            self.skipTest("Docling non installato in questo ambiente")
        from docling.models.stages.ocr import tesseract_ocr_cli_model as module

        def osd(degrees, confidence):
            return pd.DataFrame({
                "key": ["Orientation in degrees", "Orientation confidence"],
                "value": [str(degrees), str(confidence)],
            })

        self.assertEqual(module._parse_orientation(osd(180, 0.72)), 0)
        self.assertEqual(module._parse_orientation(osd(180, 12.0)), 180)

    def test_suspect_chunks_flag_unreadable_text(self):
        from rag_engine.ingestion import _suspect_text_chunks

        garbage = " ".join(["HMOTZVIYIpoOm DAISSODONG ranges ojuenb ouvrqsnatoid"] * 8)
        good = "Il calcolo degli interessi dovuti a norma dell'articolo sarà fatto annualmente con riferimento alla scadenza media e tenuto conto del periodo di accantonamento " * 2
        chunks = _make_chunks("doc", [unit(garbage, page=1), unit(good, page=2)])
        suspects = _suspect_text_chunks(chunks)
        self.assertEqual([item["page"] for item in suspects], [1])


class IngestionLogTest(unittest.TestCase):
    def test_prepare_writes_jsonl_log_and_summary(self):
        workspace = tempfile.TemporaryDirectory()
        root = Path(workspace.name)
        (root / "a.md").write_text("# Titolo\n\nTesto del documento A.", encoding="utf-8")
        (root / "b.txt").write_text("Testo del documento B.", encoding="utf-8")
        engine = RagEngine()
        with patch("rag_engine.engine.ensure_dense_index", return_value={"rebuilt": True}):
            result = engine.prepare(301, str(root), "bm25_only")
        log_path = Path(result["ingestion_log"])
        events = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
        kinds = [event["event"] for event in events]
        self.assertEqual(kinds[0], "run_start")
        self.assertEqual(kinds[-1], "run_end")
        self.assertEqual(kinds.count("doc_end"), 2)
        doc_end = next(event for event in events if event["event"] == "doc_end")
        for key in ("seconds", "chunks", "peak_rss_mb", "parser"):
            self.assertIn(key, doc_end)
        self.assertIn("chunk_size", events[0]["config"])
        self.assertTrue(log_path.with_suffix("").with_suffix(".summary.json").exists())

        # Seconda preparazione senza modifiche: nessun nuovo file di log.
        before = sorted(log_path.parent.iterdir())
        engine.prepare(301, str(root), "bm25_only")
        self.assertEqual(sorted(log_path.parent.iterdir()), before)
        workspace.cleanup()


if __name__ == "__main__":
    unittest.main()
