#!/usr/bin/env python3
"""
Interactive treemap of a Python codebase by lines of code.

- Hierarchy: dir → subdir → ... → filename
- Metric: --metric {sloc,loc,lloc,code,lines,comment,blank,complexity}
- Saves/opens an interactive HTML: treemap_loc.html

Built-in Radon backend ships by default (supports SLOC/LOC/LLOC).
If scc (https://github.com/boyter/scc) is installed, it is used automatically for faster runs.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.io as pio

try:
    from radon.raw import analyze as radon_analyze
except ImportError:  # pragma: no cover - radon is a declared dependency
    radon_analyze = None

DEFAULT_EXCLUDES = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
    ".tox",
    ".eggs",
    "dist",
    "build",
}
PY_SUFFIXES = {".py"}
BACKEND_ENV_VAR = "LOC_TREEMAP_BACKEND"
FALLBACK_BACKEND = "radon"


class MetricsRunner(ABC):
    """Abstract base class for LOC metric providers."""

    name: str = "runner"
    metric_map: dict[str, tuple[str, str]]  # cli metric -> (internal key, display label)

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


RUNNERS: dict[str, MetricsRunner] = {
    "radon": RadonRunner(),
    "scc": SccRunner(),
}
ALL_METRICS = sorted({metric for runner in RUNNERS.values() for metric in runner.metric_map})
DEFAULT_METRIC = "sloc"


def detect_default_backend() -> str:
    """Return the preferred backend when none is specified."""
    if shutil.which("scc"):
        return "scc"
    return FALLBACK_BACKEND


def select_backend(name: str | None) -> tuple[str, MetricsRunner, bool]:
    """Determine which backend to use, considering CLI argument, env, and availability."""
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


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments for the treemap generator.

    Returns:
        argparse.Namespace: Parsed command-line arguments containing:
            - backend: Metrics backend to use (radon or scc)
            - root: Root directory to scan
            - metric: Metric to visualize
            - min_lines: Minimum line threshold for files to include
            - exclude: List of directory/file names to exclude
            - follow_symlinks: Whether to follow symbolic links
            - max_depth: Maximum directory depth to traverse
            - output: Output HTML file path
    """
    p = argparse.ArgumentParser(
        description="Generate an interactive treemap of a Python tree by lines of code."
    )
    p.add_argument(
        "--backend",
        choices=RUNNERS.keys(),
        default=None,
        help=(
            "Metrics backend to use. By default the tool selects scc when available,"
            " otherwise Radon. Override via --backend or LOC_TREEMAP_BACKEND."
        ),
    )
    p.add_argument("--root", type=str, default=".", help="Root directory to scan (default: .)")
    p.add_argument(
        "--metric",
        type=str.lower,
        default=DEFAULT_METRIC,
        choices=ALL_METRICS,
        help="Metric to visualize (default: sloc). Some metrics require --backend scc.",
    )
    p.add_argument(
        "--min-lines",
        type=int,
        default=0,
        help="Ignore files with metric below this value (default: 0).",
    )
    p.add_argument(
        "--exclude",
        nargs="*",
        default=[],
        help="Directory or file *names* to exclude (exact name match).",
    )
    p.add_argument(
        "--follow-symlinks", action="store_true", help="Follow symlinks (off by default)."
    )
    p.add_argument(
        "--max-depth", type=int, default=0, help="Max directory depth to include (0 = unlimited)."
    )
    p.add_argument("--output", type=str, default="treemap_loc.html", help="Output HTML path.")
    return p.parse_args()


def should_exclude(rel_path: Path, excludes: set[str]) -> bool:
    """Return True if any component of the relative path is in the exclude set."""
    return any(part in excludes for part in rel_path.parts)


def collect_scc_file_stats(
    root: Path,
    *,
    excludes: set[str],
    follow_symlinks: bool,
    max_depth: int,
) -> list[tuple[Path, dict[str, Any]]]:
    """Run scc and return filtered per-file statistics.

    Returns:
        A list of (relative_path, stats_dict) tuples for files that satisfy the
        exclude and depth filters.
    """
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

    records: list[tuple[Path, dict[str, Any]]] = []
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


def iter_python_files(
    root: Path,
    *,
    excludes: set[str],
    follow_symlinks: bool,
    max_depth: int,
) -> Iterable[tuple[Path, int]]:
    """Iterate over Python files in directory tree with filtering."""
    root = root.resolve()
    stack: list[tuple[Path, int]] = [(root, 0)]
    while stack:
        current, depth = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    name = entry.name
                    if name in excludes:
                        continue
                    try:
                        if entry.is_symlink() and not follow_symlinks:
                            continue
                        if entry.is_dir(follow_symlinks=follow_symlinks):
                            if max_depth == 0 or depth + 1 < max_depth:
                                stack.append((Path(entry.path), depth + 1))
                        elif (
                            entry.is_file(follow_symlinks=follow_symlinks)
                            and Path(name).suffix in PY_SUFFIXES
                        ):
                            yield (Path(entry.path), depth)
                    except OSError:
                        continue
        except (NotADirectoryError, PermissionError, FileNotFoundError):
            continue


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
    rows: list[dict[str, Any]] = []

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
            raise
    return df, label, backend_name
def build_rows_from_scc(
    file_stats: Iterable[tuple[Path, dict[str, Any]]],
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


def build_tree_dataframe(df: pd.DataFrame, root: Path) -> pd.DataFrame:
    """Build hierarchical tree DataFrame for Plotly treemap visualization.

    Aggregates file metrics into parent directories and creates a hierarchical
    structure with proper parent-child relationships for treemap rendering.

    Args:
        df: Input DataFrame with columns ['parts', 'name', 'value', 'full_path']
            containing file information.
        root: Root directory Path for labeling the tree root.

    Returns:
        pd.DataFrame: Hierarchical DataFrame with columns ['id', 'label', 'parent',
            'value', 'full_path', 'is_dir'] suitable for Plotly treemap. Includes
            nodes for root, all directories, and all files.
    """

    dir_totals: dict[tuple[str, ...], int] = defaultdict(int)
    total_value = int(df["value"].sum())

    for parts, value in zip(df["parts"], df["value"], strict=False):
        for i in range(1, len(parts) + 1):
            dir_totals[tuple(parts[:i])] += int(value)

    root_label = root.name or str(root)
    root_id = root_label or "[root]"

    nodes: list[dict[str, Any]] = [
        {
            "id": root_id,
            "label": root_label or str(root),
            "parent": "",
            "value": total_value,
            "full_path": ".",
            "is_dir": True,
        }
    ]

    for path_tuple, value in sorted(dir_totals.items()):
        node_id = "/".join(path_tuple)
        parent_id = root_id if len(path_tuple) == 1 else "/".join(path_tuple[:-1])
        nodes.append(
            {
                "id": node_id,
                "label": path_tuple[-1],
                "parent": parent_id,
                "value": value,
                "full_path": node_id,
                "is_dir": True,
            }
        )

    for _, row in df.iterrows():
        parts = row["parts"]
        parent_id = root_id if not parts else "/".join(parts)
        nodes.append(
            {
                "id": row["full_path"],
                "label": row["name"],
                "parent": parent_id,
                "value": int(row["value"]),
                "full_path": row["full_path"],
                "is_dir": False,
            }
        )

    return pd.DataFrame(nodes)


def main() -> int:
    """Main entry point for the treemap generator.

    Parses command-line arguments, scans Python files, computes metrics,
    builds a hierarchical tree structure, and generates an interactive
    HTML treemap visualization.

    Returns:
        int: Exit code (0 for success, 1 for no files found, 2 for invalid root).
    """
    args = parse_args()
    root = Path(args.root).resolve()
    if not root.exists() or not root.is_dir():
        print(f"error: root not found or not a directory: {root}", file=sys.stderr)
        return 2

    try:
        df, metric_label, backend_name = analyze_directory(
            root,
            metric=args.metric,
            min_lines=args.min_lines,
            excludes=args.exclude,
            follow_symlinks=args.follow_symlinks,
            max_depth=args.max_depth,
            backend=args.backend,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if df.empty:
        print("No Python files matched the criteria.", file=sys.stderr)
        return 1

    tree_df = build_tree_dataframe(df, root)

    title_metric = metric_label.upper()
    fig = px.treemap(
        tree_df,
        ids="id",
        names="label",
        parents="parent",
        values="value",
        branchvalues="total",
        hover_data={"full_path": True, "is_dir": True},
        title=f"Python {title_metric} Treemap ({backend_name.upper()}) — {root}",
    )
    fig.update_traces(
        hovertemplate="<b>%{label}</b><br>path=%{customdata[0]}<br>"
        + title_metric
        + "=%{value}<extra></extra>"
    )

    out_path = Path(args.output).resolve()
    auto_open_env = os.environ.get("LOC_TREEMAP_AUTO_OPEN", "1").strip().lower()
    auto_open = auto_open_env not in {"0", "false", "no"}
    pio.write_html(fig, file=str(out_path), auto_open=auto_open, include_plotlyjs="cdn")
    print(f"Wrote {out_path} (backend={backend_name}, metric={metric_label})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
