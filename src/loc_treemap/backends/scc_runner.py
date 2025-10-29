"""scc-based metrics runner."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Iterable, Mapping

import pandas as pd

from loc_treemap.utils import DEFAULT_EXCLUDES, should_exclude

from .base import MetricsRunner


class SccRunner(MetricsRunner):
    name = "scc"
    metric_map = {
        "code": ("Code", "Code"),
        "lines": ("Lines", "Lines"),
        "comment": ("Comment", "Comment"),
        "blank": ("Blank", "Blank"),
        "complexity": ("Complexity", "Complexity"),
        "sloc": ("Code", "SLOC"),
        "loc": ("Lines", "LOC"),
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
        if metric.lower() == "lloc":
            raise ValueError("Logical lines of code (lloc) require --backend radon.")
        metric_field, display_label = self.resolve_metric(metric)

        excludes_set = set(DEFAULT_EXCLUDES)
        if excludes:
            excludes_set |= set(excludes)

        file_stats = collect_scc_file_stats(
            root,
            excludes=excludes_set,
            follow_symlinks=follow_symlinks,
            max_depth=max_depth,
        )
        df = build_rows_from_scc(
            file_stats,
            metric_field=metric_field,
            min_lines=min_lines,
        )
        return df, display_label


def collect_scc_file_stats(
    root: Path,
    *,
    excludes: set[str],
    follow_symlinks: bool,
    max_depth: int,
) -> list[tuple[Path, Mapping[str, Any]]]:
    """Run scc and return filtered per-file statistics."""
    cmd = [
        "scc",
        "--format",
        "json",
        "--by-file",
        "--include-ext",
        "py",
        ".",
    ]
    if follow_symlinks:
        cmd.append("--include-symlinks")
    for name in sorted(excludes):
        cmd.extend(["--exclude-dir", name])
        cmd.extend(["--exclude-file", name])

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            cwd=root,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "scc executable not found. Install scc and ensure it is on PATH."
        ) from exc
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.strip()
        msg = f"scc failed with exit code {exc.returncode}"
        if stderr:
            msg = f"{msg}: {stderr}"
        raise RuntimeError(msg) from exc

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Unable to parse scc JSON output.") from exc

    records: list[tuple[Path, Mapping[str, Any]]] = []
    for language_block in payload:
        for file_stats in language_block.get("Files", []):
            location = Path(file_stats.get("Location", ""))
            if not location:
                continue
            abs_path = location if location.is_absolute() else root / location
            try:
                rel_path = abs_path.relative_to(root)
            except ValueError:
                # Skip files outside the requested root (unexpected but defensive).
                continue
            if should_exclude(rel_path, excludes):
                continue
            depth = len(rel_path.parts) - 1
            if max_depth and depth >= max_depth:
                continue
            records.append((rel_path, file_stats))

    return records


def build_rows_from_scc(
    file_stats: Iterable[tuple[Path, Mapping[str, Any]]],
    *,
    metric_field: str,
    min_lines: int,
) -> pd.DataFrame:
    """Build DataFrame rows from scc statistics."""
    rows: list[dict[str, Any]] = []

    for rel_path, stats in file_stats:
        value_raw = stats.get(metric_field, 0)
        try:
            value = int(value_raw)
        except (TypeError, ValueError):
            continue
        if value < min_lines:
            continue
        parts = list(rel_path.parts)
        rows.append(
            {
                "parts": parts[:-1],
                "name": parts[-1],
                "value": value,
                "full_path": str(rel_path),
            }
        )

    if not rows:
        return pd.DataFrame(columns=["name", "value", "full_path"])

    return pd.DataFrame(rows)
