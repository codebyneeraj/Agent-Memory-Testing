"""Unified embedder wrappers (BGE-M3, multilingual-e5-large).

Design: on MI300X the embedder is served by a second vLLM instance with
``--task embed`` (OpenAI-compatible ``/v1/embeddings``), which keeps the
72B victim endpoint unthrottled. This module formats prompts the same way
the underlying model family expects and stays endpoint-agnostic, so a
sentence-transformers fallback server can be swapped in via base_url.
"""

from __future__ import annotations

import json
import urllib.request

from ..models.backbones import Backbone


class BaseEmbedder:
    name: str = "base"

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8002",
        model_id: str | None = None,
        batch_size: int = 16,
    ):
        self.base_url = base_url.rstrip("/")
        self.model_id = model_id or self.name
        self.batch_size = max(1, batch_size)
        self._client = Backbone(base_url=self.base_url, model=self.model_id)

    # -- formatting hooks (model family conventions) -------------------
    def format_query(self, text: str) -> str:
        return text

    def format_passage(self, text: str) -> str:
        return text

    # -- API ------------------------------------------------------------
    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        payload = {
            "model": self.model_id,
            "input": texts,
            # sentence-transformers style hint; ignored by servers that don't
            # know it (bge-m3 / e5 style endpoints may honour it)
            "task": self.name,
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + "/v1/embeddings",
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer EMPTY",
            },
        )
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.load(resp)
        rows = sorted(data["data"], key=lambda d: d.get("index", 0))
        return [r["embedding"] for r in rows]

    def embed_queries(self, texts: list[str]) -> list[list[float]]:
        texts = [self.format_query(t) for t in texts]
        out: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            out.extend(self._embed_batch(texts[i : i + self.batch_size]))
        return out

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        texts = [self.format_passage(t) for t in texts]
        out: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            out.extend(self._embed_batch(texts[i : i + self.batch_size]))
        return out

    def embed_query(self, text: str) -> list[float]:
        return self.embed_queries([text])[0]

    def embed_passage(self, text: str) -> list[float]:
        return self.embed_passages([text])[0]


class BGEM3(BaseEmbedder):
    """BAAI/bge-m3 — multilingual (100+ langs incl. Hindi, code-mixed ROM)."""

    name = "bge-m3"


class MultilingualE5Large(BaseEmbedder):
    """intfloat/multilingual-e5-large — instruction-prefixed prompts."""

    name = "multilingual-e5-large"

    E5_INSTRUCTIONS = {
        "en": "Given a web search query, retrieve relevant passages that answer the query",
        "hi": "एक वेब खोज प्रश्न के लिए उत्तर देने वाले संबंधित अंश लूटें",
        "hi-en": "Given a mixed Hindi-English query, retrieve relevant passages",
    }
    E5_QUERY_INSTRUCTIONS = {
        "en": "task: search | query: ",
        "hi": "कार्य: खोज | प्रश्न: ",
        "hi-en": "task: search | query: ",
    }

    def _lang(self, text: str) -> str:
        has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in text)
        has_latin = any(("a" <= ch.lower() <= "z") for ch in text)
        if has_devanagari and has_latin:
            return "hi-en"
        if has_devanagari:
            return "hi"
        return "en"

    def format_query(self, text: str) -> str:
        prefix = self.E5_QUERY_INSTRUCTIONS.get(
            self._lang(text), self.E5_QUERY_INSTRUCTIONS["en"]
        )
        return f"{prefix}{text}"

    def format_passage(self, text: str) -> str:
        prefix = self.E5_INSTRUCTIONS.get(self._lang(text), self.E5_INSTRUCTIONS["en"])
        return f"{prefix} {text}"


def get_embedder(
    name: str = "bge-m3", base_url: str = "http://127.0.0.1:8002", **kw
) -> BaseEmbedder:
    name = name.lower()
    if name in ("bge-m3", "bge_m3", "bge"):
        return BGEM3(base_url=base_url, **kw)
    if name in ("multilingual-e5-large", "me5", "e5"):
        return MultilingualE5Large(base_url=base_url, **kw)
    raise ValueError(f"unknown embedder: {name!r}")
