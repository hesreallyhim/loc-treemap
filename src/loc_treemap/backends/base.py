"""Base classes and helpers for metrics backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterable, Tuple

import pandas as pd


class MetricsRunner(ABC):
    """Abstract base class for LOC metric providers."""

    name: str = "runner"
    metric_map: dict[str, Tuple[str, str]]  # cli metric -> (internal key, display label)

    def resolve_metric(self, metric: str) -> tuple[str, str]:
        metric_key = metric.lower()
        if metric_key not in self.metric_map:
            supported = ", ".join(sorted(self.metric_map.keys()))
            raise ValueError(
                f"Metric '{metric}' is not supported by backend '{self.name}'. "
                f"Supported metrics: {supported}."
            )
        return self.metric_map[metric_key]

    @abstractmethod
    def analyze(
        self,
        root: Path,
        *,
        metric: str,
        min_lines: int,
        excludes: Iterable[str] | None,
        follow_symlinks: bool,
        max_depth: int,
    ) -> tuple[pd.DataFrame, str]:
        """Return DataFrame of metrics and the display label for the metric."""
