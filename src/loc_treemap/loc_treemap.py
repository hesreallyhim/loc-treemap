#!/usr/bin/env python3
"""Main entry point and re-export for loc-treemap."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import plotly.io as pio

from loc_treemap.analyzer import (
    analyze_directory,
    available_backends,
    available_metrics,
    detect_default_backend,
)
from loc_treemap.cli import handle_show_backend_flag, parse_args
from loc_treemap.treemap import build_tree_dataframe, create_treemap_figure

__all__ = [
    "analyze_directory",
    "available_backends",
    "available_metrics",
    "detect_default_backend",
    "main",
]


def _auto_open_enabled() -> bool:
    return os.environ.get("LOC_TREEMAP_AUTO_OPEN", "1").strip().lower() not in {"0", "false", "no"}


def main() -> int:
    """CLI entry point."""
    parser = parse_args()
    args = parser.parse_args()

    if handle_show_backend_flag(args):
        return 0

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
        print("No files matched the criteria.", file=sys.stderr)
        return 1

    tree_df = build_tree_dataframe(df, root)
    fig = create_treemap_figure(
        tree_df,
        root,
        metric_label=metric_label,
        backend_name=backend_name,
    )

    out_path = Path(args.output).resolve()
    include_plotlyjs: Any = "cdn"
    pio.write_html(
        fig,
        file=str(out_path),
        auto_open=_auto_open_enabled(),
        include_plotlyjs=include_plotlyjs,
    )
    print(f"Wrote {out_path} (backend={backend_name}, metric={metric_label})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
