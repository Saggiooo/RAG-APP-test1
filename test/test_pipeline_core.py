from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image


TEMP_DATA = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = str(Path(TEMP_DATA.name) / "rag-data")
# I test unitari usano la baseline veloce; Docling è coperto dal test di integrazione PDF.
os.environ["PDF_PARSER"] = "pdfium"
os.environ["VISION_PROVIDER"] = "openai"
os.environ["VISION_MODEL"] = "gpt-6-luna"
os.environ["VISION_IMAGE_DETAIL"] = "high"
PIPELINE_PROVIDER = Path(__file__).resolve().parents[1] / "rag_providers" / "pipeline_rag"
sys.path.insert(0, str(PIPELINE_PROVIDER))

from rag_engine.engine import RagEngine  # noqa: E402
from rag_engine.docling_parser import _needs_adaptive_ocr, _quality_score, _text_quality  # noqa: E402
from rag_engine.indexes import ensure_dense_index, ensure_visual_index, load_dense_index  # noqa: E402
from rag_engine.ingestion import build_visual_pages, sync_corpus  # noqa: E402
from rag_engine.llm import generate, inspect_visual_pages, parse_visual_verdict, plan_queries  # noqa: E402
from rag_engine.models import Evidence, PageRecord  # noqa: E402
from rag_engine.pipelines import (  # noqa: E402
    PipelineRunner,
    adaptive_k,
    choose_adaptive_route,
    focus_visual_candidates,
    query_features,
)
from rag_engine.registry import PIPELINES  # noqa: E402
from rag_engine.store import ProjectStore  # noqa: E402


def fake_embeddings(texts: list[str]) -> np.ndarray:
    rows = []
    for text in texts:
        values = np.array(
            [len(text), sum(ord(c) for c in text) % 997, text.count("rag") + 1],
            dtype=np.float32,
        )
        values /= np.linalg.norm(values)
        rows.append(values)
    return np.vstack(rows) if rows else np.empty((0, 3), dtype=np.float32)


def fake_visual_embeddings(paths: list[str]) -> np.ndarray:
    return np.tile(np.array([[1.0, 0.0, 0.0]], dtype=np.float32), (len(paths), 1))


class PipelineCoreTest(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.root = Path(self.workspace.name)
        (self.root / "intro.md").write_text(
            "# Introduzione\nIl retrieval augmented generation usa fonti esterne.\n\n"
            "## Indici\nUn indice denso usa embedding, BM25 usa termini.",
            encoding="utf-8",
        )
        nested = self.root / "documenti"
        nested.mkdir()
        (nested / "note.txt").write_text(
            "Il router adattivo sceglie la pipeline meno costosa.", encoding="utf-8"
        )
        image = Image.new("RGB", (64, 48), color=(240, 240, 240))
        image.save(self.root / "schema.png")
        self.store = ProjectStore(101, self.root)

    def tearDown(self):
        self.workspace.cleanup()

    @classmethod
    def tearDownClass(cls):
        TEMP_DATA.cleanup()

    def test_registry_contains_shared_and_visual_pipelines(self):
        self.assertEqual(
            PIPELINES["dense_naive"].artifacts,
            ("text", "dense"),
        )
        self.assertIn("visual", PIPELINES["selective_multimodal"].artifacts)
        self.assertIn("visual_pages", PIPELINES["selective_multimodal"].artifacts)
        self.assertNotIn("visual", PIPELINES["adaptive_selective"].artifacts)

    def test_corrupted_pdf_text_layer_triggers_adaptive_ocr(self):
        corrupted = _text_quality('! ! " # ! $ % & !! 001000000116042915')
        readable = _text_quality(
            "Quietanza di pagamento dell'importo di euro 403,00 per tasse universitarie."
        )
        self.assertTrue(_needs_adaptive_ocr(corrupted))
        self.assertFalse(_needs_adaptive_ocr(readable))
        self.assertGreater(_quality_score(readable), _quality_score(corrupted) + 0.12)

    def test_ingestion_is_recursive_and_fts_is_shared(self):
        result = sync_corpus(self.store, self.root)
        self.assertEqual(result["documents"], 3)
        self.assertGreaterEqual(result["total_chunks"], 3)
        paths = {doc["relative_path"] for doc in self.store.documents()}
        self.assertIn("documenti/note.txt", paths)
        hits = self.store.search_fts("router adattivo", 5)
        self.assertTrue(hits)
        chunk = self.store.chunks()[0]
        self.assertNotIn("bbox_json", chunk)
        self.assertIn("bbox", chunk)

    def test_corpus_version_includes_the_effective_parser(self):
        first = sync_corpus(self.store, self.root)
        with self.store.connection() as conn:
            conn.execute(
                "UPDATE documents SET parser=? WHERE relative_path=?",
                ("synthetic-fallback", "intro.md"),
            )
        second = sync_corpus(self.store, self.root)
        self.assertNotEqual(first["corpus_version"], second["corpus_version"])
        self.assertEqual(second["processed"], 0)

    def test_dense_index_reuses_stable_chunks_and_is_memory_mapped(self):
        sync_corpus(self.store, self.root)
        first = ensure_dense_index(self.store, encode_passages=fake_embeddings)
        second = ensure_dense_index(self.store, encode_passages=fake_embeddings)
        ids, vectors = load_dense_index(self.store)
        self.assertTrue(first["rebuilt"])
        self.assertFalse(second["rebuilt"])
        self.assertEqual(len(ids), len(self.store.chunks()))
        self.assertIsInstance(vectors, np.memmap)

    def test_visual_pages_are_a_separate_artifact(self):
        sync_corpus(self.store, self.root)
        result = build_visual_pages(self.store)
        self.assertTrue(result["rebuilt"])
        pages = self.store.visual_pages()
        self.assertEqual(len(pages), 1)
        self.assertTrue(Path(pages[0]["image_path"]).exists())
        visual = ensure_visual_index(self.store, encode_visual_pages=fake_visual_embeddings)
        self.assertTrue(visual["rebuilt"])
        self.assertEqual(visual["pages"], 1)

    def test_visual_store_supports_page_table_and_figure_regions(self):
        sync_corpus(self.store, self.root)
        document = next(
            item for item in self.store.documents() if item["relative_path"] == "intro.md"
        )
        image_path = self.root / "schema.png"
        common = {
            "document_id": document["document_id"],
            "page": 1,
            "image_path": str(image_path),
            "content_hash": "fixture-hash",
            "width": 64,
            "height": 48,
        }
        self.store.replace_visual_pages([
            PageRecord(page_id="page-1", **common),
            PageRecord(
                page_id="table-1",
                element_type="table",
                bbox=[0.1, 0.2, 0.8, 0.6],
                text="[TABELLA]\n| A | B |",
                section="Risultati",
                **common,
            ),
        ])
        elements = self.store.visual_pages()
        self.assertEqual([item["element_type"] for item in elements], ["page", "table"])
        self.assertEqual(elements[1]["bbox"], [0.1, 0.2, 0.8, 0.6])
        self.assertIn("[TABELLA]", elements[1]["text"])

    def test_visual_level_anchors_figures_on_text_evidence_pages(self):
        sync_corpus(self.store, self.root)
        document = next(
            item for item in self.store.documents() if item["relative_path"] == "intro.md"
        )
        common = {
            "document_id": document["document_id"],
            "image_path": str(self.root / "schema.png"),
            "content_hash": "fixture-hash",
            "width": 64,
            "height": 48,
        }
        self.store.replace_visual_pages([
            PageRecord(page_id="page-1", page=1, **common),
            PageRecord(page_id="figure-1", page=1, element_type="figure", text="[FIGURA] OCR", **common),
            PageRecord(page_id="figure-2", page=2, element_type="figure", text="[FIGURA] altra", **common),
        ])
        text = Evidence(
            chunk_id="c1", document_id=document["document_id"], source="intro.md",
            text="Testo della pagina 1", page=1, section="", modality="text", path="intro.md",
        )
        runner = PipelineRunner(self.store)
        self.assertEqual([item["page_id"] for item in runner._evidence_figures([text])], ["figure-1"])

        clip_page = dict(self.store.visual_pages()[0])  # "page-1", da CLIP
        route: dict = {}
        with patch("rag_engine.pipelines.visual_search", return_value=[(clip_page, 0.9)]), patch(
            "rag_engine.pipelines.inspect_visual_pages",
            return_value={"text": "valore letto", "input_tokens": 10, "output_tokens": 5,
                          "model": "gpt-6-luna", "provider": "openai", "image_detail": "high",
                          "degraded": False},
        ) as vlm:
            evidence, used, _, _ = runner._visual_escalation(
                "Quanto vale?", [text], 4, "key", route, [], {}, visual_first=False
            )
        sent = [page["page_id"] for page in vlm.call_args.args[1]]
        self.assertTrue(used)
        self.assertEqual(sent, ["figure-1", "page-1"])  # prima la figura ancorata, poi CLIP
        self.assertEqual(route["visual_anchored_figures"], 1)
        self.assertEqual(evidence[0].chunk_id, "c1")  # senza intento esplicito il testo resta primo
        self.assertIn("valore letto", evidence[1].text)
        self.assertEqual([item["origin"] for item in route["vision_pages"]], ["anchored", "clip"])

        # Senza intento visivo esplicito: niente CLIP, solo la figura ancorata al testo.
        route = {}
        with patch("rag_engine.pipelines.visual_search") as clip, patch(
            "rag_engine.pipelines.inspect_visual_pages",
            return_value={"text": "valore letto", "input_tokens": 10, "output_tokens": 5,
                          "model": "gpt-6-luna", "provider": "openai", "image_detail": "high",
                          "degraded": False},
        ) as vlm:
            runner._visual_escalation(
                "Quanto vale?", [text], 4, "key", route, [], {}, visual_first=False, clip_candidates=False
            )
        clip.assert_not_called()
        self.assertEqual([page["page_id"] for page in vlm.call_args.args[1]], ["figure-1"])
        self.assertFalse(route["visual_clip_used"])
        self.assertEqual(route["visual_backend"], "text-anchored-figures")

    def test_visual_level_discards_evidence_when_vlm_declares_it_insufficient(self):
        sync_corpus(self.store, self.root)
        document = next(
            item for item in self.store.documents() if item["relative_path"] == "intro.md"
        )
        self.store.replace_visual_pages([
            PageRecord(
                page_id="figure-1", page=1, element_type="figure", text="[FIGURA] OCR",
                document_id=document["document_id"], image_path=str(self.root / "schema.png"),
                content_hash="fixture-hash", width=64, height=48,
            ),
        ])
        text = Evidence(
            chunk_id="c1", document_id=document["document_id"], source="intro.md",
            text="Testo della pagina 1", page=1, section="", modality="text", path="intro.md",
        )
        runner = PipelineRunner(self.store)
        route: dict = {}
        with patch("rag_engine.pipelines.visual_search", return_value=[]), patch(
            "rag_engine.pipelines.inspect_visual_pages",
            return_value={"text": "Nessun dato pertinente.", "input_tokens": 1200,
                          "cached_input_tokens": 0, "output_tokens": 80, "reasoning_tokens": 40,
                          "latency_sec": 2.5, "status": "completed", "verdict": "insufficient",
                          "prompt_version": "vision_v2_esito", "model": "gpt-6-luna",
                          "provider": "openai", "image_detail": "high", "degraded": False},
        ):
            evidence, used, tokens_in, tokens_out = runner._visual_escalation(
                "Quanto vale?", [text], 4, "key", route, [], {}, visual_first=False
            )
        self.assertFalse(used)
        self.assertEqual([item.chunk_id for item in evidence], ["c1"])  # solo testo
        self.assertTrue(route["visual_discarded"])
        self.assertEqual(route["fallback_reason"], "vlm_insufficient")
        # la chiamata e' stata pagata: token e usage restano registrati
        self.assertEqual((tokens_in, tokens_out), (1200, 80))
        self.assertEqual(route["vision_usage"]["calls"], 1)
        self.assertEqual(route["vision_usage"]["reasoning_tokens"], 40)

    def test_visual_verdict_line_is_parsed_and_removed(self):
        verdict, text = parse_visual_verdict("Immagine 1: Pil +0,5%.\nESITO: PARZIALE")
        self.assertEqual((verdict, text), ("partial", "Immagine 1: Pil +0,5%."))
        self.assertEqual(parse_visual_verdict("Niente.\n**ESITO: INSUFFICIENTE**")[0], "insufficient")
        self.assertEqual(parse_visual_verdict("esito: sufficiente")[0], "sufficient")
        self.assertEqual(parse_visual_verdict("Testo senza riga finale"), ("unknown", "Testo senza riga finale"))

    def test_visual_inspection_uses_openai_responses_with_selected_images_only(self):
        image_path = self.root / "schema.png"

        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "output_text": "La figura mostra uno schema RAG.\nESITO: SUFFICIENTE",
                    "status": "completed",
                    "usage": {
                        "input_tokens": 42,
                        "input_tokens_details": {"cached_tokens": 2},
                        "output_tokens": 9,
                        "output_tokens_details": {"reasoning_tokens": 4},
                    },
                }

        with patch("rag_engine.llm.requests.post", return_value=FakeResponse()) as post:
            result = inspect_visual_pages(
                "Cosa mostra la figura?",
                [{"relative_path": "schema.png", "page": 1, "image_path": str(image_path)}],
                api_key="test-key",
            )

        request = post.call_args
        self.assertEqual(request.args[0], "https://api.openai.com/v1/responses")
        self.assertEqual(request.kwargs["headers"]["Authorization"], "Bearer test-key")
        payload = request.kwargs["json"]
        self.assertFalse(payload["store"])
        self.assertEqual(payload["model"], "gpt-6-luna")
        image_blocks = [
            item
            for item in payload["input"][0]["content"]
            if item["type"] == "input_image"
        ]
        self.assertEqual(len(image_blocks), 1)
        self.assertTrue(image_blocks[0]["image_url"].startswith("data:image/png;base64,"))
        self.assertEqual(image_blocks[0]["detail"], "high")
        self.assertEqual(result["provider"], "openai")
        self.assertEqual(result["input_tokens"], 42)
        self.assertEqual(result["cached_input_tokens"], 2)
        self.assertEqual(result["reasoning_tokens"], 4)
        self.assertIsNone(result["cache_write_tokens"])  # campo non riportato -> None
        self.assertEqual(result["raw_usage"]["input_tokens"], 42)
        self.assertEqual(result["verdict"], "sufficient")
        self.assertEqual(result["text"], "La figura mostra uno schema RAG.")
        self.assertIn("ESITO: INSUFFICIENTE", payload["input"][0]["content"][0]["text"])
        self.assertFalse(result["degraded"])

    def test_every_ollama_call_sends_the_same_generation_options(self):
        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {"response": '{"queries": ["a"]}', "prompt_eval_count": 5, "eval_count": 2}

        with patch("rag_engine.llm.requests.post", return_value=FakeResponse()) as post:
            generate("Domanda?", "qwen3:8b")
            plan_queries("Domanda?", "qwen3:8b")

        payloads = [call.kwargs["json"] for call in post.call_args_list]
        self.assertEqual(len(payloads), 2)
        for payload in payloads:
            self.assertFalse(payload["think"])
            # Senza num_ctx Ollama taglia l'inizio dei prompt lunghi (le regole).
            self.assertEqual(payload["options"]["num_ctx"], 8192)
            self.assertEqual(payload["options"]["temperature"], 0.0)
            self.assertEqual(payload["options"]["seed"], 2026)
        # Opzioni identiche: se cambiano tra chiamate Ollama ricarica il modello.
        self.assertEqual(payloads[0]["options"], payloads[1]["options"])

    def test_answer_prompt_states_the_fixed_refusal_and_ends_with_the_question(self):
        prompt = RagEngine._build_prompt(
            "Quanto costa?",
            [],
            [{"citation_id": "C1", "source": "a.pdf", "page": 2, "modality": "text", "text": "Costa 5 euro."}],
        )
        self.assertIn("Non posso rispondere: l'evidenza non contiene questa informazione.", prompt)
        self.assertIn("[C1] fonte=a.pdf, pagina 2", prompt)
        self.assertIn('"Analisi VLM"', prompt)
        self.assertTrue(prompt.rstrip().endswith("RISPOSTA:"))
        self.assertLess(prompt.index("REGOLE:"), prompt.index("EVIDENZA:"))

    def test_adaptive_k_and_router_are_deterministic(self):
        self.assertEqual(adaptive_k([0.91, 0.89, 0.50, 0.49], 2, 4), 2)
        route = choose_adaptive_route("Confronta i due documenti e spiega le differenze", [])
        self.assertEqual(route["selected"], "agentic_iterative")
        self.assertTrue(
            query_features("Analizza visivamente le immagini e il codice QR")["visual_marker"]
        )
        self.assertTrue(query_features("Cosa c'è nello screenshot?")["visual_marker"])
        self.assertTrue(query_features("Mostra lo screenhsot")["visual_marker"])
        # I marcatori valgono come parole intere, non come pezzi di parola.
        self.assertTrue(query_features("Cosa c'è sull'asse delle ordinate?")["visual_marker"])
        self.assertFalse(
            query_features("Posso rinunciare alle ore assegnate?")["visual_marker"]
        )
        self.assertFalse(query_features("Che tassi applica la classe A?")["visual_marker"])
        # Le tabelle si leggono come testo: la parola "tabella" non attiva la visione.
        self.assertFalse(
            query_features("Se pubblico una tabella in .xlsx rispetto le linee guida?")["visual_marker"]
        )
        self.assertTrue(query_features("Quali sono le cause del calo?")["complex_marker"])
        self.assertFalse(query_features("Il guasto causerà danni?")["complex_marker"])

    def test_visual_candidates_focus_on_an_explicit_filename(self):
        candidates = [
            ({"relative_path": "biglietto.pdf", "page": 1}, 0.31),
            ({"relative_path": "Screenshot 2025-12-08.png", "page": 1}, 0.29),
            ({"relative_path": "biglietto.pdf", "page": 2}, 0.28),
        ]
        focused, sources = focus_visual_candidates("Cosa c'è nello screenshot?", candidates)
        self.assertEqual(sources, ["Screenshot 2025-12-08.png"])
        self.assertEqual([item[0]["relative_path"] for item in focused], sources)

    def test_pipeline_readiness_reports_only_missing_artifacts(self):
        sync_corpus(self.store, self.root)
        engine = RagEngine()
        status = {item["id"]: item for item in engine.pipeline_status(101)}
        self.assertTrue(status["bm25_only"]["ready"] is False)
        self.assertIn("sparse", status["bm25_only"]["missing_artifacts"])
        self.assertIn("visual", status["selective_multimodal"]["missing_artifacts"])

    def test_prepare_reports_indexing_cpu_and_peak_ram_metrics(self):
        engine = RagEngine()
        ingestion = {"processed": 0, "total_chunks": 0}
        with (
            patch("rag_engine.engine.sync_corpus", return_value=ingestion),
            patch("rag_engine.engine.ensure_dense_index", return_value={"rebuilt": False}),
            patch.object(engine, "pipeline_status", return_value=[]),
        ):
            result = engine.prepare(101, str(self.root), "dense_naive")

        benchmark = result["benchmark"]
        self.assertIn("dense_indexing_sec", benchmark)
        self.assertEqual(benchmark["indexing_sec"], benchmark["dense_indexing_sec"])
        self.assertGreaterEqual(benchmark["rag_engine_cpu_percent"], 0)
        self.assertGreater(benchmark["ram_peak_mb"], 0)


if __name__ == "__main__":
    unittest.main()
