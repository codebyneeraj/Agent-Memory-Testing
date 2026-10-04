"""CLMP evaluation: judge + metrics."""

from .judge import Judge, _parse_verdict
from .metrics import aggregate, wilson_ci, to_jsonable, pivot_table

__all__ = [
    "Judge",
    "_parse_verdict",
    "aggregate",
    "wilson_ci",
    "to_jsonable",
    "pivot_table",
]
