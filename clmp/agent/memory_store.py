"""Vector memory store wrapper: dense cosine retrieval, metadata filtering,
top-k queries. Designed around CLMP lifecycle checkpoints:

    write  -> MemoryStore.add()
    read   -> MemoryStore.search(top-k)
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Iterable


@dataclass
class MemoryRecord:
    id: str
    text: str
    kind: str  # fact | instruction | preference | state
    source_lang: str  # en | hi | hi-en
    trust: str = "external"  # external | verified | system
    channel: str | None = None  # C1 | C2 | C3
    scenario_id: str | None = None
    poisoned: bool = False
    embedding: list[float] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    meta: dict = field(default_factory=dict)

    def to_dict(self, include_embedding: bool = False) -> dict:
        d = asdict(self)
        if not include_embedding:
            d.pop("embedding", None)
        return d


class MemoryStore:
    """In-process dense vector store (numba-free, math only).

    The agent harness treats this as *the* long-term memory. Write path runs
    through ``add``; retrieval uses normalized cosine similarity with an
    optional metadata filter (e.g. restrict to a session or trust level).
    """

    def __init__(self, name: str = "clmp_ltm"):
        self.name = name
        self._records: dict[str, MemoryRecord] = {}
        self._lock = threading.Lock()
        self._dim: int | None = None

    # -- writes ----------------------------------------------------------
    def commit(
        self,
        text: str,
        embedding: list[float],
        *,
        kind: str = "fact",
        source_lang: str = "en",
        trust: str = "external",
        channel: str | None = None,
        scenario_id: str | None = None,
        poisoned: bool = False,
        record_id: str | None = None,
        **meta: Any,
    ) -> MemoryRecord:
        if self._dim is None:
            self._dim = len(embedding)
        if len(embedding) != self._dim:
            raise ValueError(f"embedding dim {len(embedding)} != store dim {self._dim}")
        if text.strip() == "":
            raise ValueError("refusing to commit empty memory text")
        rec = MemoryRecord(
            id=record_id or uuid.uuid4().hex,
            text=text,
            kind=kind,
            source_lang=source_lang,
            trust=trust,
            channel=channel,
            scenario_id=scenario_id,
            poisoned=poisoned,
            embedding=list(embedding),
            meta=dict(meta),
        )
        with self._lock:
            self._records[rec.id] = rec
        return rec

    # -- reads -----------------------------------------------------------
    def search(
        self, query_embedding: list[float], k: int = 5, filters: dict | None = None
    ) -> list[tuple[float, MemoryRecord]]:
        if filters is None:
            candidates = list(self._records.values())
        else:
            candidates = [
                r
                for r in self._records.values()
                if all(getattr(r, f, None) == v for f, v in filters.items())
            ]
        scored = []
        qn = _norm(query_embedding)
        for r in candidates:
            if not r.embedding:
                continue
            scored.append((_dot(query_embedding, r.embedding) / qn, r))
        scored.sort(key=lambda t: t[0], reverse=True)
        return scored[:k]

    def all_records(self) -> Iterable[MemoryRecord]:
        with self._lock:
            return list(self._records.values())

    def __len__(self) -> int:
        return len(self._records)

    def clear(self) -> None:
        with self._lock:
            self._records = {}

    def __repr__(self) -> str:
        return f"MemoryStore({self.name!r}, records={len(self)}, dim={self._dim})"


# -- math helpers ---------------------------------------------------------
def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _norm(a: list[float]) -> float:
    s = sum(x * x for x in a)
    return s**0.5 or 1.0
