"""Radon-based metrics runner."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd

from loc_treemap.utils import DEFAULT_EXCLUDES, iter_python_files

from .base import MetricsRunner

try:
    from radon.raw import analyze as radon_analyze  # type: ignore import
except ImportError:  # pragma: no cover - radon is declared dependency but guard anyway
    radon_analyze = None


class RadonRunner(MetricsRunner):
    name = "radon"
    metric_map = {
        "sloc": ("sloc", "SLOC"),
        "loc": ("loc", "LOC"),
        "lloc": ("lloc", "LLOC"),
        # Common aliases so commands don't break when switching backends.
        "code": ("sloc", "SLOC"),
        "lines": ("loc", "LOC"),
    }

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
        if radon_analyze is None:
            raise RuntimeError(
                "Radon backend requested but radon is not installed. "
                "Re-install the package with radon or select --backend scc."
            )
        metric_key, display_label = self.resolve_metric(metric)
        excludes_set = set(DEFAULT_EXCLUDES)
        if excludes:
            excludes_set |= set(excludes)

        files = iter_python_files(
            root,
            excludes=excludes_set,
            follow_symlinks=follow_symlinks,
            max_depth=max_depth,
        )
        df = build_rows_from_radon(root, files, which=metric_key, min_lines=min_lines)
        return df, display_label


def metric_from_radon(text: str, which: str) -> int:
    """Compute code metrics using Radon analysis."""
    if radon_analyze is None:
        raise RuntimeError("Radon analysis requested but radon is not available.")
    try:
        rm = radon_analyze(text)
        if which == "loc":
            return int(rm.loc)
        if which == "lloc":
            return int(rm.lloc)
        return int(rm.sloc)
    except Exception:
        return 0


def build_rows_from_radon(
    root: Path, files: Iterable[tuple[Path, int]], which: str, min_lines: int
) -> pd.DataFrame:
    """Build DataFrame rows using Radon metrics."""
    rows: list[dict[str, str | int | list[str]]] = []

    for fpath, _depth in files:
        try:
            text = Path(fpath).read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        value = metric_from_radon(text, which)
        if value < min_lines:
            continue
        rel = fpath.relative_to(root)
        parts = list(rel.parts)
        rows.append(
            {
                "parts": parts[:-1],
                "name": parts[-1],
                "value": value,
                "full_path": str(rel),
            }
        )

    if not rows:
        return pd.DataFrame(columns=["name", "value", "full_path"])

    return pd.DataFrame(rows)
