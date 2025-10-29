"""Command-line parsing for loc-treemap."""

from __future__ import annotations

import argparse

from loc_treemap.analyzer import (
    BACKEND_ENV_VAR,
    DEFAULT_METRIC,
    available_backends,
    available_metrics,
    detect_default_backend,
)


def parse_args() -> argparse.ArgumentParser:
    """Parse command-line arguments for the treemap generator."""
    backends = available_backends()
    metrics = available_metrics()
    parser = argparse.ArgumentParser(
        description=(
            "Generate an interactive treemap of a codebase by lines of code.\n\n"
            "Tip: install the scc CLI for huge speedups; Radon ships with the package and is the"
            " fallback when scc is missing (and the only backend that supports --metric lloc)."
        )
    )
    parser.add_argument(
        "--backend",
        choices=sorted(backends.keys()),
        default=None,
        help=(
            "Metrics backend to use. By default the tool selects scc when available, "
            f"otherwise Radon (override via --backend or {BACKEND_ENV_VAR})."
        ),
    )
    parser.add_argument("--root", type=str, default=".", help="Root directory to scan (default: .)")
    parser.add_argument(
        "--metric",
        type=str.lower,
        default=DEFAULT_METRIC,
        choices=metrics,
        help="Metric to visualize (default: sloc). Some metrics require specific backends.",
    )
    parser.add_argument(
        "--min-lines",
        type=int,
        default=0,
        help="Ignore files with metric below this value (default: 0).",
    )
    parser.add_argument(
        "--exclude",
        nargs="*",
        default=[],
        help="Directory or file *names* to exclude (exact name match).",
    )
    parser.add_argument(
        "--follow-symlinks", action="store_true", help="Follow symlinks (off by default)."
    )
    parser.add_argument(
        "--max-depth", type=int, default=0, help="Max directory depth to include (0 = unlimited)."
    )
    parser.add_argument("--output", type=str, default="treemap_loc.html", help="Output HTML path.")
    parser.add_argument(
        "--show-default-backend",
        action="store_true",
        help="Print the backend that would be chosen automatically and exit.",
    )
    return parser


def handle_show_backend_flag(args: argparse.Namespace) -> bool:
    """Return True if --show-default-backend was handled (and program should exit)."""
    if getattr(args, "show_default_backend", False):
        print(detect_default_backend())
        return True
    return False
