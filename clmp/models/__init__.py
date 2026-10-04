"""CLMP model clients (local vLLM endpoints)."""

from .backbones import Backbone, wait_until_ready
from .embedders import BaseEmbedder, BGEM3, MultilingualE5Large, get_embedder

__all__ = [
    "Backbone",
    "wait_until_ready",
    "BaseEmbedder",
    "BGEM3",
    "MultilingualE5Large",
    "get_embedder",
]
