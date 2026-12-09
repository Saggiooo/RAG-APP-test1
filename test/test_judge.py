"""Test del giudice (test/eval/judge_answers.py, rubrica v2) senza chiamate API."""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent / "eval"))

import judge_answers as ja  # noqa: E402


class JudgeRubricTest(unittest.TestCase):
    def test_parses_the_three_judgments(self):
        outcome = ja._parse_verdict(json.dumps({
            "verdetto": "corretta",
            "errori_aggiuntivi": True,
            "fedelta": "parzialmente_supportata",
            "motivazione": "importo giusto, frase sull'ISEE sbagliata",
        }))
        self.assertEqual(outcome["verdict"], "corretta")
        self.assertIs(outcome["extra_errors"], True)
        self.assertEqual(outcome["faithfulness"], "parzialmente_supportata")

    def test_rejects_missing_or_invalid_fields(self):
        with self.assertRaises(ValueError):
            ja._parse_verdict(json.dumps({"verdetto": "corretta", "fedelta": "supportata"}))
        with self.assertRaises(ValueError):
            ja._parse_verdict(json.dumps({"verdetto": "corretta", "errori_aggiuntivi": False, "fedelta": "forse"}))
        with self.assertRaises(ValueError):
            ja._parse_verdict(json.dumps({"verdetto": "quasi", "errori_aggiuntivi": False, "fedelta": "supportata"}))

    def test_prompt_contains_evidence_with_labels_and_limits(self):
        citations = [
            {"citation_id": "C1", "source": "esterni/10_INPS.pdf", "page": 10, "modality": "text", "text": "Esonero del 50 per cento."},
            {"citation_id": "C2", "source": "esterni/10_INPS.pdf", "page": 11, "modality": "text", "text": "x" * 5000},
        ]
        evidence = ja.format_evidence(citations)
        self.assertIn("[C1] 10_INPS.pdf, p. 10, text", evidence)
        self.assertIn("Esonero del 50 per cento.", evidence)
        self.assertIn("[...]", evidence)  # chunk lungo troncato
        self.assertLess(len(evidence), ja.EVIDENCE_CHARS_PER_ITEM * 2 + 200)
        prompt = ja.JUDGE_PROMPT.format(
            question="Q", answerable="si", ground_truth="50 %", evidence=evidence, answer="100 %"
        )
        self.assertIn("EVIDENZA FORNITA AL SISTEMA", prompt)
        self.assertIn('"fedelta"', prompt)
        self.assertEqual(ja.format_evidence([]), "(nessuna evidenza recuperata)")

    def test_agreement_block_reports_kappa_and_confusion(self):
        pairs = [("corretta", "corretta")] * 6 + [("errata", "errata")] * 3 + [("parziale", "corretta")]
        block = ja._agreement_block(pairs, lambda v: v in ja.CORRECT_VERDICTS, random.Random(1), 200)
        self.assertEqual(block["n"], 10)
        self.assertAlmostEqual(block["raw_agreement"], 0.9)
        self.assertEqual(block["confusion"]["parziale -> corretta"], 1)
        self.assertGreater(block["kappa"], 0.6)



def _message(payload: dict | None, stop_reason: str = "end_turn") -> SimpleNamespace:
    content = [SimpleNamespace(type="text", text=json.dumps(payload))] if payload else []
    return SimpleNamespace(
        stop_reason=stop_reason,
        stop_details=SimpleNamespace(category="cyber") if stop_reason == "refusal" else None,
        content=content,
        model="claude-sonnet-5-5",
        usage=SimpleNamespace(input_tokens=1900, output_tokens=700),
    )


class FakeBatches:
    def __init__(self):
        self.created = []

    def create(self, requests):
        self.created.append(requests)
        return SimpleNamespace(id=f"msgbatch_{len(self.created)}")

    def retrieve(self, batch_id):
        counts = SimpleNamespace(processing=0, succeeded=1, errored=1, canceled=0, expired=0)
        return SimpleNamespace(processing_status="ended", request_counts=counts)

    def results(self, batch_id):
        ok = {"verdetto": "corretta", "errori_aggiuntivi": False, "fedelta": "supportata", "motivazione": "ok"}
        yield SimpleNamespace(custom_id="r00001", result=SimpleNamespace(type="succeeded", message=_message(ok)))
        yield SimpleNamespace(custom_id="r00002", result=SimpleNamespace(type="succeeded", message=_message(None, "refusal")))
        yield SimpleNamespace(custom_id="r00003", result=SimpleNamespace(type="errored", error=SimpleNamespace(type="api_error")))


class JudgeBatchTest(unittest.TestCase):
    def setUp(self):
        import judge_anthropic

        self.tmp = tempfile.TemporaryDirectory()
        self.run_dir = Path(self.tmp.name)
        (self.run_dir / "manifest.json").write_text(json.dumps({"model": "qwen3:8b", "results_class": "local-only"}))
        rows = []
        for index in range(1, 4):
            trace = self.run_dir / f"Q{index}-hybrid_rrf-r1.json"
            trace.write_text(json.dumps({"citations": [{"citation_id": "C1", "source": "a.pdf", "page": 1, "text": "Testo."}]}))
            rows.append({
                "question_id": f"Q{index}", "pipeline_requested": "hybrid_rrf", "repetition": "1",
                "question": "Domanda?", "answer": "Risposta.", "ground_truth": "Risposta.",
                "answerable": "True", "category": "fact", "trace_file": str(trace), "error": "",
            })
        with (self.run_dir / "results.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        self.batches = FakeBatches()
        judge_anthropic._CLIENT = SimpleNamespace(messages=SimpleNamespace(batches=self.batches))
        self.addCleanup(setattr, judge_anthropic, "_CLIENT", None)
        self.addCleanup(self.tmp.cleanup)

    def submit_args(self, **extra):
        return argparse.Namespace(run=str(self.run_dir), judge_model="claude-sonnet-5-5", effort="medium",
                                  out=None, all_repetitions=False, force=False, **extra)

    def test_submit_collect_and_resubmit_failures(self):
        ja.batch_submit(self.submit_args())
        params = self.batches.created[0][0]["params"]
        self.assertEqual(len(self.batches.created[0]), 3)
        self.assertEqual(params["model"], "claude-sonnet-5-5")
        self.assertEqual(params["output_config"]["effort"], "medium")
        self.assertEqual(params["output_config"]["format"]["type"], "json_schema")
        self.assertNotIn("fallbacks", params)  # rifiutato dal Batches API
        with self.assertRaises(SystemExit):  # batch aperto: niente doppio invio
            ja.batch_submit(self.submit_args())

        ja.batch_collect(argparse.Namespace(run=str(self.run_dir), batch_id=None, all_repetitions=False))
        judged = list(csv.DictReader((self.run_dir / "judgments.csv").open(encoding="utf-8")))
        self.assertEqual([(r["question_id"], r["verdict"], r["precise"]) for r in judged], [("Q1", "corretta", "True")])
        self.assertEqual(judged[0]["judge_provider"], "anthropic-batch")
        meta = json.loads((self.run_dir / "judgments.meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["batch_ids"], ["msgbatch_1"])
        self.assertEqual(meta["judge_effort"], "medium")

        ja.batch_submit(self.submit_args())  # reinvia solo il rifiuto e l'errore
        self.assertEqual(len(self.batches.created[1]), 2)


if __name__ == "__main__":
    unittest.main()
