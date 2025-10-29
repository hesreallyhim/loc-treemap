#!/usr/bin/env python3
"""
Interactive treemap of a Python codebase by lines of code using scc.

- Hierarchy: dir → subdir → ... → filename
- Metric: --metric {code,lines,comment,blank,complexity,sloc,loc}  (default: code)
- Saves/opens an interactive HTML: treemap_loc.html

Requires:  pip install plotly pandas
           install scc (https://github.com/boyter/scc)
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.io as pio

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
SCC_METRIC_FIELDS = {
    "code": "Code",
    "lines": "Lines",
    "comment": "Comment",
    "blank": "Blank",
    "complexity": "Complexity",
    "sloc": "Code",
    "loc": "Lines",
}
SCC_UNSUPPORTED_METRICS = {
    "lloc": "Logical lines of code is not available from scc.",
}


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments for the treemap generator.

    Returns:
        argparse.Namespace: Parsed command-line arguments containing:
            - root: Root directory to scan
            - metric: scc metric to visualize
            - min_lines: Minimum line threshold for files to include
            - exclude: List of directory/file names to exclude
            - follow_symlinks: Whether to follow symbolic links
            - max_depth: Maximum directory depth to traverse
            - output: Output HTML file path
    """
    p = argparse.ArgumentParser(
        description="Generate an interactive treemap of a Python tree by lines of code (scc)."
    )
    p.add_argument("--root", type=str, default=".", help="Root directory to scan (default: .)")
    p.add_argument(
        "--metric",
        type=str.lower,
        default="code",
        choices=["code", "lines", "comment", "blank", "complexity", "sloc", "loc", "lloc"],
        help="scc metric to visualize (default: code). 'sloc' and 'loc' are aliases for code/lines.",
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


def resolve_metric_choice(metric: str) -> str:
    """Map the CLI metric choice to the corresponding scc JSON field."""
    if metric in SCC_UNSUPPORTED_METRICS:
        raise ValueError(SCC_UNSUPPORTED_METRICS[metric])
    try:
        return SCC_METRIC_FIELDS[metric]
    except KeyError as exc:
        raise ValueError(f"Unsupported metric: {metric}") from exc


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


def build_rows(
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

    excludes = set(args.exclude) | DEFAULT_EXCLUDES

    try:
        metric_field = resolve_metric_choice(args.metric)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        file_stats = collect_scc_file_stats(
            root,
            excludes=excludes,
            follow_symlinks=args.follow_symlinks,
            max_depth=args.max_depth,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    df = build_rows(
        file_stats,
        metric_field=metric_field,
        min_lines=args.min_lines,
    )

    if df.empty:
        print("No Python files matched the criteria.", file=sys.stderr)
        return 1

    tree_df = build_tree_dataframe(df, root)

    title_metric = args.metric.upper()
    fig = px.treemap(
        tree_df,
        ids="id",
        names="label",
        parents="parent",
        values="value",
        branchvalues="total",
        hover_data={"full_path": True, "is_dir": True},
        title=f"Python {title_metric} Treemap — {root}",
    )
    fig.update_traces(
        hovertemplate="<b>%{label}</b><br>path=%{customdata[0]}<br>"
        + title_metric
        + "=%{value}<extra></extra>"
    )

    out_path = Path(args.output).resolve()
    pio.write_html(fig, file=str(out_path), auto_open=True, include_plotlyjs="cdn")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
