"""Metrics backend registry."""

from __future__ import annotations

from .radon_runner import RadonRunner
from .scc_runner import SccRunner

RUNNERS = {
    "radon": RadonRunner(),
    "scc": SccRunner(),
}

__all__ = ["RUNNERS", "RadonRunner", "SccRunner"]
