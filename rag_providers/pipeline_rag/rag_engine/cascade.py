"""Regola di arresto della escalation cascade.

Il modulo separa tre responsabilita':

1. ``gate_features``: estrae segnali economici (nessuna chiamata a modelli) dalla domanda
   e dall'evidenza prodotta da un livello. Le feature vengono salvate nel trace di ogni
   livello, cosi' da poter addestrare/calibrare offline una regola migliore.
2. ``SufficiencyGate``: decide se fermarsi. Senza modello usa la baseline ``heuristic_v1``
   (confidence euristica + soglia per livello, non calibrata); con un file JSON usa una
   regressione logistica per livello.
3. ``load_gate``: carica il gate configurato una sola volta (cache per path+mtime).

Formato del modello logistico (``CASCADE_GATE_MODEL``)::

    {
      "name": "logistic_v1",
      "levels": {
        "hybrid_rrf": {"intercept": -1.2, "weights": {"best_dense": 3.1, ...}, "threshold": 0.7},
        ...
      }
    }

I livelli assenti nel file ricadono sulla baseline euristica.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .config import CASCADE_GATE_MODEL, CASCADE_THRESHOLDS
from .models import Evidence


def _sigmoid(value: float) -> float:
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


def heuristic_confidence(evidence: list[Evidence]) -> float:
    """Confidence ``heuristic_v1``: identica a ``evidence_sufficiency`` (pipelines.py).

    Combina miglior similarita' densa, margine tra i primi due, quantita' di evidenza e
    miglior punteggio del reranker (se presente). Non e' una probabilita' calibrata.
    """
    if not evidence:
        return 0.0
    dense = sorted((item.scores["dense"] for item in evidence if "dense" in item.scores), reverse=True)
    reranker = sorted(
        (item.scores["reranker"] for item in evidence if "reranker" in item.scores), reverse=True
    )
    best_dense = dense[0] if dense else 0.0
    dense_margin = dense[0] - dense[1] if len(dense) > 1 else best_dense
    dense_component = max(0.0, min(1.0, (best_dense - 0.45) / 0.35))
    margin_component = max(0.0, min(1.0, dense_margin / 0.12))
    coverage_component = min(1.0, len(evidence) / 3.0)
    rerank_component = 0.5 if not reranker else _sigmoid(reranker[0])
    return (
        0.45 * dense_component
        + 0.15 * margin_component
        + 0.15 * coverage_component
        + 0.25 * rerank_component
    )


def gate_features(
    question_features: dict[str, Any],
    evidence: list[Evidence],
) -> dict[str, float]:
    """Feature numeriche per la regola di arresto. Costo: solo aritmetica sui punteggi."""
    dense = sorted((item.scores["dense"] for item in evidence if "dense" in item.scores), reverse=True)
    reranker = sorted(
        (item.scores["reranker"] for item in evidence if "reranker" in item.scores), reverse=True
    )
    bm25 = [item.scores.get("bm25", 0.0) for item in evidence]
    best_dense = dense[0] if dense else 0.0
    return {
        "evidence_count": float(len(evidence)),
        "source_count": float(len({item.source for item in evidence})),
        "best_dense": round(best_dense, 6),
        "dense_margin": round(dense[0] - dense[1], 6) if len(dense) > 1 else round(best_dense, 6),
        "mean_dense": round(sum(dense) / len(dense), 6) if dense else 0.0,
        "bm25_hits": float(sum(1 for value in bm25 if value > 0)),
        "has_reranker": 1.0 if reranker else 0.0,
        "best_reranker": round(reranker[0], 6) if reranker else 0.0,
        "reranker_margin": round(reranker[0] - reranker[1], 6) if len(reranker) > 1 else 0.0,
        "heuristic_confidence": round(heuristic_confidence(evidence), 6),
        "q_token_count": float(question_features.get("token_count", 0)),
        "q_complex_marker": 1.0 if question_features.get("complex_marker") else 0.0,
        "q_visual_marker": 1.0 if question_features.get("visual_marker") else 0.0,
        "q_quoted_or_code": 1.0 if question_features.get("quoted_or_code") else 0.0,
        "q_multi_clause": 1.0 if question_features.get("multi_clause") else 0.0,
    }


class SufficiencyGate:
    """Decide se l'evidenza di un livello e' sufficiente per fermare la cascata."""

    def __init__(self, model: dict[str, Any] | None = None, source: str = ""):
        self.model = model or {}
        self.source = source
        self.name = str(self.model.get("name", "logistic")) if self.model else "heuristic_v1"

    def decide(self, level: str, features: dict[str, float]) -> dict[str, Any]:
        if features.get("evidence_count", 0.0) <= 0:
            return {
                "gate": self.name,
                "score": 0.0,
                "threshold": None,
                "sufficient": False,
                "reason": "no_evidence",
            }
        level_model = (self.model.get("levels") or {}).get(level)
        if level_model:
            logit = float(level_model.get("intercept", 0.0))
            for name, weight in (level_model.get("weights") or {}).items():
                logit += float(weight) * float(features.get(name, 0.0))
            score = _sigmoid(logit)
            threshold = float(level_model.get("threshold", 0.5))
            gate = self.name
        else:
            score = float(features.get("heuristic_confidence", 0.0))
            threshold = float(CASCADE_THRESHOLDS.get(level, 0.52))
            gate = "heuristic_v1"
        return {
            "gate": gate,
            "score": round(score, 4),
            "threshold": threshold,
            "sufficient": score >= threshold,
            "reason": "score_above_threshold" if score >= threshold else "score_below_threshold",
        }


_GATE_CACHE: dict[tuple[str, float], SufficiencyGate] = {}


def load_gate(path: str | None = None) -> SufficiencyGate:
    path = (path if path is not None else CASCADE_GATE_MODEL).strip()
    if not path:
        return SufficiencyGate()
    model_path = Path(path).expanduser()
    if not model_path.is_file():
        raise FileNotFoundError(f"CASCADE_GATE_MODEL non trovato: {model_path}")
    key = (str(model_path.resolve()), model_path.stat().st_mtime)
    if key not in _GATE_CACHE:
        _GATE_CACHE.clear()
        _GATE_CACHE[key] = SufficiencyGate(
            json.loads(model_path.read_text(encoding="utf-8")), source=str(model_path)
        )
    return _GATE_CACHE[key]
