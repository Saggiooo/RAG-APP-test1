"""Log strutturato (JSON Lines) di una preparazione del corpus.

Ogni ``prepare`` che elabora qualcosa produce in
``<DATA_DIR>/projects/<id>/ingestion_logs/``:

* ``<run_id>.jsonl``: un evento per riga, scritto e svuotato su disco subito
  (si può seguire dal vivo con ``tail -f``). Eventi: ``run_start``,
  ``doc_start``, ``docling_window``, ``doc_end``, ``doc_skipped``,
  ``stage`` (BM25, embedding, indice visuale), ``run_end``;
* ``<run_id>.summary.json``: il riepilogo finale (lo stesso di ``run_end``).

Memoria: ``rss_mb`` è un'istantanea del processo al momento dell'evento;
``peak_rss_mb`` è il massimo *campionato* ogni 0,2 s durante il documento o la
fase (non il picco esatto del kernel). Le due grandezze non vanno confuse.
"""

from __future__ import annotations

import json
import os
import platform
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil


def _rss_bytes(process: psutil.Process) -> int:
    total = 0
    try:
        processes = [process, *process.children(recursive=True)]
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        processes = [process]
    for item in processes:
        try:
            total += item.memory_info().rss
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return total


def host_info() -> dict[str, Any]:
    memory = psutil.virtual_memory()
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "memory_total_mb": round(memory.total / 1024 / 1024),
        "torch_threads": _torch_threads(),
    }


def _torch_threads() -> int | None:
    try:
        import torch

        return int(torch.get_num_threads())
    except Exception:
        return None


class IngestionLog:
    """Scrive eventi JSONL e campiona il picco di RSS del processo."""

    def __init__(self, directory: Path, run_id: str | None = None, sample_sec: float = 0.2):
        directory.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id or (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"-{uuid.uuid4().hex[:6]}"
        )
        self.path = directory / f"{self.run_id}.jsonl"
        self.summary_path = directory / f"{self.run_id}.summary.json"
        self._stream = self.path.open("a", encoding="utf-8")
        self._lock = threading.Lock()
        self._process = psutil.Process(os.getpid())
        self._started = time.perf_counter()
        self._peak = 0
        self._run_peak = 0
        self._stop = threading.Event()
        self._sample_sec = sample_sec
        self._thread = threading.Thread(target=self._sample_loop, daemon=True)
        self._thread.start()

    # -- memoria ---------------------------------------------------------
    def _sample_loop(self) -> None:
        while not self._stop.wait(self._sample_sec):
            self._sample()

    def _sample(self) -> int:
        rss = _rss_bytes(self._process)
        with self._lock:
            self._peak = max(self._peak, rss)
            self._run_peak = max(self._run_peak, rss)
        return rss

    def reset_peak(self) -> None:
        with self._lock:
            self._peak = 0
        self._sample()

    def peak_mb(self) -> float:
        self._sample()
        with self._lock:
            return round(self._peak / 1024 / 1024, 1)

    def run_peak_mb(self) -> float:
        self._sample()
        with self._lock:
            return round(self._run_peak / 1024 / 1024, 1)

    # -- eventi ----------------------------------------------------------
    def elapsed(self) -> float:
        return round(time.perf_counter() - self._started, 3)

    def event(self, kind: str, **data: Any) -> None:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "elapsed_sec": self.elapsed(),
            "event": kind,
            "rss_mb": round(self._sample() / 1024 / 1024, 1),
            **data,
        }
        line = json.dumps(record, ensure_ascii=False, default=str)
        with self._lock:
            self._stream.write(line + "\n")
            self._stream.flush()
            os.fsync(self._stream.fileno())

    def write_summary(self, summary: dict[str, Any]) -> None:
        tmp = self.summary_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        os.replace(tmp, self.summary_path)

    def close(self, keep: bool = True) -> None:
        self._stop.set()
        self._thread.join(timeout=2)
        with self._lock:
            self._stream.close()
        if not keep:
            for path in (self.path, self.summary_path):
                if path.exists():
                    path.unlink()
