"""Regola di arresto della escalation cascade.

Il modulo separa tre responsabilita':

1. ``gate_features``: estrae segnali economici (nessuna chiamata a modelli) dalla domanda
   e dall'evidenza prodotta da un livello. Le feature vengono salvate nel trace di ogni
   livello, cosi' da poter addestrare/calibrare offline una regola migliore.
2. ``SufficiencyGate``: decide se fermarsi. Senza modello usa la confidence euristica
   ``heuristic_v2`` (normalizzazione e soglie per livello tarate sul validation); con un file JSON usa una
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
import re
import unicodedata
from pathlib import Path
from typing import Any

from .config import (
    CASCADE_GATE_MODEL,
    CASCADE_THRESHOLDS,
    SUFFICIENCY_DENSE_LOW,
    SUFFICIENCY_DENSE_SPAN,
    SUFFICIENCY_MARGIN_SCALE,
    SUFFICIENCY_THRESHOLD_RERANKED,
    SUFFICIENCY_THRESHOLD_TEXT,
    SUFFICIENCY_VERSION,
)
from .models import Evidence


# Frase di rifiuto imposta dal prompt di generazione (regola 8 di ANSWER_PROMPT).
REFUSAL_MARKER = "non posso rispondere"


def is_refusal(answer: str) -> bool:
    """Rifiuto pieno: la risposta *inizia* con la frase di rifiuto del prompt.

    Segnale della salita su rifiuto (CASCADE_REFUSAL_ESCALATION). Una risposta parziale che
    risponde a una parte e usa la frase solo per dichiarare cosa manca (regole 7 e 8 del
    prompt) NON conta: nella quarta prova (C04, luna) salire da una risposta parziale ha
    portato a una risposta errata, perche' gli appunti del livello successivo avevano perso
    la parte giusta. La formattazione iniziale (grassetto, virgolette, spazi) si ignora.
    """
    text = " ".join(str(answer).casefold().split()).lstrip(" *_\"'«»“”‘’`>#-")
    return text.startswith(REFUSAL_MARKER)


def mentions_refusal(answer: str) -> bool:
    """La frase di rifiuto compare in un punto qualsiasi (anche dopo una risposta parziale)."""
    return REFUSAL_MARKER in " ".join(str(answer).casefold().split())


ANSWER_CHECKS = ("off", "refusal", "grounding")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_CITATION = re.compile(r"\[(C\d+)\]")


def _number_key(token: str) -> str:
    """Forma confrontabile di un numero: 16.000 -> 16000, 0,7 -> 0.7 (convenzione italiana)."""
    return token.replace(".", "").replace(",", ".").rstrip(".")


def answer_check(answer: str, citations: list[dict], question: str = "") -> dict[str, Any]:
    """Controllo locale e gratuito della risposta (nessun modello): serve alla cascata per
    capire se l'evidenza del livello ha prodotto una risposta affidabile.

    - ``refusal``: la risposta contiene la frase di rifiuto del prompt;
    - ``ungrounded_numbers``: numeri (almeno due cifre) assenti dall'evidenza e dalla domanda,
      segno tipico di un dato inventato;
    - ``invalid_citations``: citazioni [Cn] che non corrispondono all'evidenza;
    - ``uncited``: risposta senza alcuna citazione (e senza rifiuto).
    Un calcolo corretto puo' produrre un numero nuovo (falso allarme): l'effetto netto va
    misurato (simulazione con ``--answer-check``).
    """
    refusal = is_refusal(answer)
    body = _CITATION.sub(" ", answer)
    source_text = " ".join(str(item.get("text", "")) for item in citations) + " " + question
    allowed = {_number_key(token) for token in _NUMBER.findall(source_text)}
    ungrounded = []
    for token in _NUMBER.findall(body):
        key = _number_key(token)
        if sum(char.isdigit() for char in token) > 1 and key not in allowed and token not in ungrounded:
            ungrounded.append(token)
    used = set(_CITATION.findall(answer))
    allowed_ids = {str(item.get("citation_id", "")) for item in citations}
    invalid = sorted(used - allowed_ids)
    uncited = not refusal and not used
    issues = [
        name
        for name, flag in (
            ("refusal", refusal),
            ("ungrounded_numbers", bool(ungrounded)),
            ("invalid_citations", bool(invalid)),
            ("uncited", uncited),
        )
        if flag
    ]
    return {
        "refusal": refusal,
        "partial_refusal": not refusal and mentions_refusal(answer),
        "ungrounded_numbers": ungrounded,
        "invalid_citations": invalid,
        "uncited": uncited,
        "issues": issues,
    }


def answer_needs_escalation(check: dict[str, Any], mode: str) -> bool:
    """``refusal``: sale solo sul rifiuto; ``grounding``: anche su numeri non ancorati o
    citazioni non valide/assenti; ``off``: mai."""
    if mode == "off":
        return False
    if mode == "refusal":
        return bool(check.get("refusal"))
    return bool(check.get("issues"))


def _sigmoid(value: float) -> float:
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


def heuristic_confidence(evidence: list[Evidence]) -> float:
    """Confidence di sufficienza (``heuristic_v2``), unica per tutte le pipeline.

    Combina miglior similarita' densa, margine tra i primi due, quantita' di evidenza e
    miglior punteggio del reranker (se presente). Pesi di v1; normalizzazione tarata sulla
    distribuzione E5 del validation (config.SUFFICIENCY_*). Non e' una probabilita'.
    """
    if not evidence:
        return 0.0
    dense = sorted((item.scores["dense"] for item in evidence if "dense" in item.scores), reverse=True)
    reranker = sorted(
        (item.scores["reranker"] for item in evidence if "reranker" in item.scores), reverse=True
    )
    best_dense = dense[0] if dense else 0.0
    dense_margin = dense[0] - dense[1] if len(dense) > 1 else best_dense
    dense_component = max(0.0, min(1.0, (best_dense - SUFFICIENCY_DENSE_LOW) / SUFFICIENCY_DENSE_SPAN))
    margin_component = max(0.0, min(1.0, dense_margin / SUFFICIENCY_MARGIN_SCALE))
    coverage_component = min(1.0, len(evidence) / 3.0)
    rerank_component = 0.5 if not reranker else _sigmoid(reranker[0])
    return (
        0.45 * dense_component
        + 0.15 * margin_component
        + 0.15 * coverage_component
        + 0.25 * rerank_component
    )


def sufficiency_threshold(evidence: list[Evidence]) -> float:
    """Soglia tarata: piu' alta se l'evidenza ha il punteggio del reranker (altra scala)."""
    if any("reranker" in item.scores for item in evidence):
        return SUFFICIENCY_THRESHOLD_RERANKED
    return SUFFICIENCY_THRESHOLD_TEXT


# Parole funzionali e generiche delle domande: non dicono nulla su "dove" stia la risposta.
_COVERAGE_STOPWORDS = frozenset(
    """
    alla alle allo agli anche avere aveva avevano come con cosa cui dal dalla dalle dallo dagli degli
    dei del della delle dello dopo dove essere fino gli hanno il la le lo nei nel nella nelle nello
    non per piu poi quale quali quando quanta quante quanti quanto quella quelle quelli quello questa
    queste questi questo secondo sono sotto stata stato sua sue suo suoi sulla sulle sullo tra fra una
    uno che chi era sei mio mia miei mie tuo tua puo possono deve devono serve servono ogni ancora
    tutto tutti tutte molto meno circa anno anni nell all dell sull qual devo negli
    """.split()
)
_STEM_CHARS = 5


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in text if not unicodedata.combining(char))


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:[.,][0-9]+)*", _normalize(text))


def query_terms(question: str) -> list[str]:
    """Termini di contenuto della domanda: numeri e parole di almeno 4 lettere non funzionali."""
    terms = []
    for token in _tokens(question):
        if any(char.isdigit() for char in token) or (len(token) >= 4 and token not in _COVERAGE_STOPWORDS):
            if token not in terms:
                terms.append(token)
    return terms


def _covered(terms: list[str], text: str) -> set[str]:
    words = set(_tokens(text))
    stems = {word[:_STEM_CHARS] for word in words if len(word) >= _STEM_CHARS}
    found = set()
    for term in terms:
        if term in words or (not term[0].isdigit() and len(term) > _STEM_CHARS and term[:_STEM_CHARS] in stems):
            found.add(term)
    return found


def query_coverage(question: str, evidence: list[Evidence]) -> tuple[float, float]:
    """Quota dei termini della domanda presenti nell'evidenza: (tutta l'evidenza, miglior chunk).

    Segnale lessicale economico, indipendente dalla similarita' densa (che con il nostro
    modello di embedding sta sempre tra 0,85 e 0,94 e non separa evidenza buona e cattiva).
    Confronto per parola intera o per prefisso di 5 caratteri (seggi/seggio, deputati/deputato).
    """
    terms = query_terms(question)
    if not terms or not evidence:
        return 0.0, 0.0
    union = _covered(terms, " ".join(item.text for item in evidence))
    best = max(len(_covered(terms, item.text)) for item in evidence)
    return round(len(union) / len(terms), 6), round(best / len(terms), 6)


def gate_features(
    question_features: dict[str, Any],
    evidence: list[Evidence],
    question: str = "",
) -> dict[str, float]:
    """Feature numeriche per la regola di arresto. Costo: solo aritmetica su punteggi e testo."""
    coverage, best_chunk_coverage = query_coverage(question, evidence) if question else (0.0, 0.0)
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
        "query_coverage": coverage,
        "best_chunk_coverage": best_chunk_coverage,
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
        self.name = str(self.model.get("name", "logistic")) if self.model else SUFFICIENCY_VERSION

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
            threshold = float(CASCADE_THRESHOLDS.get(level, SUFFICIENCY_THRESHOLD_RERANKED))
            gate = SUFFICIENCY_VERSION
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
