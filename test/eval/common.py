"""Funzioni condivise dagli script di valutazione della tesi.

Convenzioni:
- il dataset e' un CSV con le colonne di ``test/dataset_pipelines_template.csv`` piu'
  l'eventuale colonna ``split`` (validation/test);
- una "run" e' una cartella prodotta da ``test/benchmark_pipelines.py`` (results.csv,
  manifest.json e un trace JSON per ogni coppia domanda-pipeline);
- i giudizi sono in ``judgments.csv`` prodotto da ``judge_answers.py``.
"""

from __future__ import annotations

import csv
import json
import math
import os
import re
import statistics
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]
PROVIDER = REPO_ROOT / "rag_providers" / "pipeline_rag"
if str(PROVIDER) not in sys.path:
    sys.path.insert(0, str(PROVIDER))
# Il config del motore crea DATA_DIR all'import: fuori dal container usiamo una cartella temporanea.
os.environ.setdefault("DATA_DIR", str(Path(tempfile.gettempdir()) / "rag-eval-data"))

from rag_engine.cascade import ANSWER_CHECKS, SufficiencyGate, answer_check, answer_needs_escalation, gate_features, is_refusal  # noqa: E402
from rag_engine.config import CASCADE_THRESHOLDS  # noqa: E402
from rag_engine.models import Evidence  # noqa: E402
from rag_engine.pipelines import query_features  # noqa: E402

# Livelli testuali della cascata (ordine di costo) e livello visuale finale.
TEXT_LEVELS = ["hybrid_rrf", "hybrid_reranked", "agentic_iterative"]
VISUAL_LEVEL = "selective_multimodal"
STRONG_REFERENCE = "agentic_iterative"  # "pipeline avanzata sempre attiva"
CHEAP_REFERENCE = "hybrid_rrf"

VERDICTS = ("corretta", "parziale", "errata", "rifiuto_corretto", "rifiuto_errato")
CORRECT_VERDICTS = {"corretta", "rifiuto_corretto"}
VERDICT_SCORE = {
    "corretta": 1.0,
    "rifiuto_corretto": 1.0,
    "parziale": 0.5,
    "errata": 0.0,
    "rifiuto_errato": 0.0,
}

RETRIEVAL_FEATURES = [
    "best_dense",
    "dense_margin",
    "mean_dense",
    "bm25_hits",
    "source_count",
    "evidence_count",
    "has_reranker",
    "best_reranker",
    "reranker_margin",
    "query_coverage",
    "best_chunk_coverage",
]
QUERY_FEATURES = ["q_token_count", "q_complex_marker", "q_quoted_or_code", "q_multi_clause"]


# ----------------------------------------------------------------------------- CSV / IO
def read_csv(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        return [dict(row) for row in csv.DictReader(stream)]


def write_csv(path: str | Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = []
        for row in rows:
            for key in row:
                if key not in fieldnames:
                    fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: str | Path, data: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def parse_list(value: str | None) -> list[str]:
    return [item.strip() for item in (value or "").split(";") if item.strip()]


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    normalized = str(value or "").strip().casefold()
    if normalized in {"false", "0", "no", "n"}:
        return False
    if normalized in {"true", "1", "yes", "y", "si", "sì"}:
        return True
    return default


def to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        result = float(value)
        return default if math.isnan(result) else result
    except (TypeError, ValueError):
        return default


def normalized_tokens(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", (text or "").casefold())
    without_marks = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.findall(r"\w+", without_marks, flags=re.UNICODE)


# ----------------------------------------------------------------------------- dataset
def load_dataset(path: str | Path) -> dict[str, dict[str, str]]:
    rows = [row for row in read_csv(path) if (row.get("question") or "").strip()]
    dataset: dict[str, dict[str, str]] = {}
    for index, row in enumerate(rows, start=1):
        question_id = (row.get("question_id") or f"q{index:04d}").strip()
        row["question_id"] = question_id
        dataset[question_id] = row
    return dataset


def corpus_origin(item: dict[str, str]) -> str:
    """Origine dei documenti gold: ``sintetici`` (scritti per la tesi), ``esterni`` (reali),
    ``misto`` oppure ``senza_risposta`` (nessuna fonte gold)."""
    folders = {source.split("/", 1)[0] for source in parse_list(item.get("gold_sources")) if "/" in source}
    if not folders:
        return "senza_risposta"
    if folders == {"sintetici"}:
        return "sintetici"
    if folders == {"esterni"}:
        return "esterni"
    return "misto"


def split_of(dataset: dict[str, dict[str, str]], split: str | None) -> set[str]:
    if not split:
        return set(dataset)
    return {qid for qid, row in dataset.items() if (row.get("split") or "").strip() == split}


# ----------------------------------------------------------------------------- run
class Run:
    """Una esecuzione del benchmark: righe per (domanda, pipeline) e trace completi."""

    def __init__(self, run_dir: str | Path):
        self.dir = Path(run_dir)
        self.manifest = json.loads((self.dir / "manifest.json").read_text(encoding="utf-8"))
        self.rows = read_csv(self.dir / "results.csv")
        self._by_key: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
        for row in self.rows:
            self._by_key[(row["question_id"], row["pipeline_requested"])].append(row)
        self._trace_cache: dict[str, dict] = {}

    @property
    def pipelines(self) -> list[str]:
        return list(dict.fromkeys(row["pipeline_requested"] for row in self.rows))

    @property
    def question_ids(self) -> list[str]:
        return list(dict.fromkeys(row["question_id"] for row in self.rows))

    def row(self, question_id: str, pipeline: str) -> dict[str, str] | None:
        """Riga della prima ripetizione riuscita (qualita'), con latenze mediate sulle ripetizioni."""
        rows = [row for row in self._by_key.get((question_id, pipeline), []) if not row.get("error")]
        if not rows:
            return None
        rows.sort(key=lambda row: int(row.get("repetition") or 1))
        primary = dict(rows[0])
        for field in (
            "total_latency_sec",
            "rag_latency_sec",
            "retrieval_latency_sec",
            "reranking_latency_sec",
            "visual_latency_sec",
            "generation_latency_sec",
        ):
            values = [to_float(row.get(field)) for row in rows if row.get(field) not in (None, "")]
            if values:
                primary[field] = str(statistics.fmean(values))
        primary["repetitions_used"] = str(len(rows))
        return primary

    def trace(self, row: dict[str, str]) -> dict:
        path = row.get("trace_file") or ""
        candidate = Path(path)
        if not candidate.is_file():
            candidate = self.dir / Path(path).name
        key = str(candidate)
        if key not in self._trace_cache:
            self._trace_cache[key] = json.loads(candidate.read_text(encoding="utf-8"))
        return self._trace_cache[key]

    def route(self, row: dict[str, str]) -> dict:
        try:
            return json.loads(row.get("route") or "{}")
        except json.JSONDecodeError:
            return {}


def evidence_from_citations(citations: Iterable[dict]) -> list[Evidence]:
    evidence: list[Evidence] = []
    for item in citations:
        evidence.append(
            Evidence(
                chunk_id=str(item.get("chunk_id", "")),
                document_id=str(item.get("document_id", "")),
                source=str(item.get("source", "")),
                text=str(item.get("text", "")),
                page=item.get("page"),
                section=str(item.get("section", "")),
                modality=str(item.get("modality", "text")),
                path=str(item.get("path", "")),
                bbox=item.get("bbox"),
                scores={key: float(value) for key, value in (item.get("scores") or {}).items()},
            )
        )
    return evidence


def level_features(run: Run, row: dict[str, str], question: str) -> dict[str, float]:
    """Le stesse feature che la cascata calcola online, ricostruite dal trace."""
    citations = run.trace(row).get("citations", [])
    return gate_features(query_features(question), evidence_from_citations(citations), question)


# ----------------------------------------------------------------------------- giudizi
def load_judgments(path: str | Path | None) -> dict[tuple[str, str], dict[str, str]]:
    if not path:
        return {}
    judgments: dict[tuple[str, str], dict[str, str]] = {}
    for row in read_csv(path):
        if str(row.get("repetition", "1")) not in {"", "1"}:
            continue
        judgments[(row["question_id"], row["pipeline"])] = row
    return judgments


def is_correct(judgments: dict, question_id: str, pipeline: str, row: dict[str, str] | None) -> bool | None:
    """Correttezza binaria: dal giudice se disponibile, altrimenti euristica di fallback."""
    judged = judgments.get((question_id, pipeline))
    if judged and judged.get("verdict") in VERDICT_SCORE:
        return judged["verdict"] in CORRECT_VERDICTS
    if row is None:
        return None
    # Fallback deterministico (solo per prove senza giudice): rifiuto corretto oppure token-F1 >= 0.5.
    answerable = parse_bool(row.get("answerable"), True)
    abstained = parse_bool(row.get("abstained"), False)
    if not answerable:
        return abstained
    return (not abstained) and to_float(row.get("answer_token_f1")) >= 0.5


def judged_flag(judgments: dict, question_id: str, pipeline: str, field: str) -> bool | None:
    """Campo booleano del giudice (``precise``, ``faithful``, ``extra_errors``); None se assente.

    ``faithful`` e' vuoto per i rifiuti puri (fedelta' non applicabile).
    """
    value = (judgments.get((question_id, pipeline)) or {}).get(field)
    if value in (None, ""):
        return None
    return parse_bool(value, False)


def answer_score(judgments: dict, question_id: str, pipeline: str, row: dict[str, str] | None) -> float | None:
    judged = judgments.get((question_id, pipeline))
    if judged and judged.get("verdict") in VERDICT_SCORE:
        return VERDICT_SCORE[judged["verdict"]]
    correct = is_correct(judgments, question_id, pipeline, row)
    return None if correct is None else float(correct)


# ----------------------------------------------------------------------------- costi
def llm_calls(pipeline: str, route: dict) -> int:
    """Chiamate al modello linguistico per il solo recupero (la generazione finale e' a parte)."""
    if pipeline == "agentic_iterative":
        return 1 + (1 if route.get("correction") else 0)
    return 0


def level_increment(run: Run, row: dict[str, str], level: str, previous: list[str]) -> dict[str, float]:
    """Costo aggiuntivo di un livello quando viene eseguito dentro la cascata.

    Il reranker riusa il pool del livello ibrido, quindi in cascata costa solo il
    reranking; agente e livello visuale hanno un recupero proprio.
    """
    route = run.route(row)
    if level == "hybrid_reranked" and "hybrid_rrf" in previous:
        latency = to_float(row.get("reranking_latency_sec"))
    elif level == VISUAL_LEVEL:
        latency = to_float(row.get("visual_latency_sec"))
    else:
        latency = to_float(row.get("rag_latency_sec"))
    return {
        "latency": latency,
        "retrieval_input_tokens": to_float(row.get("retrieval_input_tokens")),
        "retrieval_output_tokens": to_float(row.get("retrieval_output_tokens")),
        "llm_calls": float(llm_calls(level, route)),
        "cloud_images": to_float(row.get("vision_images_sent")) if level == VISUAL_LEVEL else 0.0,
        "cloud_cost_usd": to_float(row.get("vision_cost_usd")) if level == VISUAL_LEVEL else 0.0,
    }


def generation_cost(row: dict[str, str]) -> dict[str, float]:
    return {
        "latency": to_float(row.get("generation_latency_sec")),
        "tokens": to_float(row.get("input_tokens"))
        - to_float(row.get("retrieval_input_tokens"))
        + to_float(row.get("output_tokens"))
        - to_float(row.get("retrieval_output_tokens")),
        "llm_calls": 1.0,
    }


def static_cost(run: Run, row: dict[str, str], pipeline: str) -> dict[str, float]:
    route = run.route(row)
    return {
        "latency": to_float(row.get("total_latency_sec")),
        "tokens": to_float(row.get("input_tokens")) + to_float(row.get("output_tokens")),
        "llm_calls": float(llm_calls(pipeline, route)) + 1.0,
        "cloud_images": to_float(row.get("vision_images_sent")),
        "cloud_cost_usd": to_float(row.get("vision_cost_usd")),
    }


# ----------------------------------------------------------------------------- statistica
def percentile(values: list[float], quantile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def token_overlap(reference: str, text: str) -> float:
    """Recall dei token del riferimento contenuti nel testo (per proporre i chunk gold)."""
    ref = Counter(normalized_tokens(reference))
    if not ref:
        return 0.0
    got = Counter(normalized_tokens(text))
    return sum((ref & got).values()) / sum(ref.values())


def answer_check_policy(choice: str | None, manifest: dict) -> str:
    """Controllo della risposta per la simulazione (``off``/``refusal``/``grounding``): scelta
    esplicita, altrimenti quella del motore nel manifest; run precedenti: ``off``, oppure
    ``refusal`` se il motore aveva solo la salita su rifiuto."""
    if choice:
        return choice
    status = manifest.get("engine_status") or {}
    if status.get("cascade_answer_check") in ANSWER_CHECKS:
        return status["cascade_answer_check"]
    return "refusal" if status.get("cascade_refusal_escalation") else "off"


def answer_step_limit(choice: int | None, manifest: dict) -> int:
    """Limite di salite per rifiuto (0 = illimitato): esplicito, altrimenti quello del motore
    nel manifest; le run precedenti al limite non lo avevano (illimitato)."""
    if choice is not None:
        return choice
    return int((manifest.get("engine_status") or {}).get("cascade_refusal_max_steps", 0) or 0)


def heuristic_gate() -> SufficiencyGate:
    return SufficiencyGate()


__all__ = [
    "CASCADE_THRESHOLDS",
    "CHEAP_REFERENCE",
    "CORRECT_VERDICTS",
    "QUERY_FEATURES",
    "RETRIEVAL_FEATURES",
    "Run",
    "STRONG_REFERENCE",
    "SufficiencyGate",
    "TEXT_LEVELS",
    "VERDICTS",
    "VERDICT_SCORE",
    "VISUAL_LEVEL",
    "corpus_origin",
    "ANSWER_CHECKS",
    "answer_check",
    "answer_check_policy",
    "answer_step_limit",
    "answer_needs_escalation",
    "is_refusal",
    "judged_flag",
]
