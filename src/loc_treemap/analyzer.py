"""Backend selection and analysis orchestration."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Iterable

import pandas as pd

from loc_treemap.backends import RUNNERS
from loc_treemap.backends.base import MetricsRunner

FALLBACK_BACKEND = "radon"
BACKEND_ENV_VAR = "LOC_TREEMAP_BACKEND"
DEFAULT_METRIC = "sloc"


def available_backends() -> dict[str, MetricsRunner]:
    """Return a copy of the backend registry."""
    return dict(RUNNERS)


def available_metrics() -> list[str]:
    """Return a sorted list of all metrics exposed by any backend."""
    metrics = {metric for runner in RUNNERS.values() for metric in runner.metric_map}
    return sorted(metrics)


def detect_default_backend() -> str:
    """Return the preferred backend when none is specified."""
    if shutil.which("scc"):
        return "scc"
    return FALLBACK_BACKEND


def select_backend(name: str | None) -> tuple[str, MetricsRunner, bool]:
    """Determine which backend to use, considering CLI argument, env, and availability.

    Returns:
        (backend_name, runner, explicit_flag)
    """
    explicit = False
    if name:
        backend_name = name.lower()
        explicit = True
    else:
        env_value = os.environ.get(BACKEND_ENV_VAR, "").strip().lower()
        if env_value:
            backend_name = env_value
            explicit = True
        else:
            backend_name = detect_default_backend()

    if backend_name not in RUNNERS:
        available = ", ".join(RUNNERS)
        raise ValueError(f"Unknown backend '{backend_name}'. Available backends: {available}.")
    if backend_name == "scc" and not shutil.which("scc"):
        raise RuntimeError(
            "scc backend selected but the 'scc' executable was not found on PATH. "
            "Install scc or choose --backend radon."
        )
    return backend_name, RUNNERS[backend_name], explicit


def analyze_directory(
    root: Path,
    *,
    metric: str,
    min_lines: int,
    excludes: Iterable[str] | None,
    follow_symlinks: bool,
    max_depth: int,
    backend: str | None = None,
) -> tuple[pd.DataFrame, str, str]:
    """Analyze a directory using the selected backend.

    Returns:
        (dataframe, metric_label, backend_name)
    """
    root = root.resolve()
    backend_name, runner, explicit = select_backend(backend)
    metric_lower = metric.lower()
    try:
        df, label = runner.analyze(
            root,
            metric=metric,
            min_lines=min_lines,
            excludes=excludes,
            follow_symlinks=follow_symlinks,
            max_depth=max_depth,
        )
    except ValueError as exc:
        if (
            not explicit
            and backend_name != FALLBACK_BACKEND
            and FALLBACK_BACKEND in RUNNERS
            and metric_lower == "lloc"
        ):
            fallback_runner = RUNNERS[FALLBACK_BACKEND]
            df, label = fallback_runner.analyze(
                root,
                metric=metric,
                min_lines=min_lines,
                excludes=excludes,
                follow_symlinks=follow_symlinks,
                max_depth=max_depth,
            )
            backend_name = FALLBACK_BACKEND
            print(
                "info: metric 'lloc' requires Radon; falling back to radon backend.",
                file=sys.stderr,
            )
        else:
            raise exc
    return df, label, backend_name
