#!/usr/bin/env python3
"""Benchmark runner for loc-treemap using either the Radon or scc backend."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass, asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Sequence

import pandas as pd

SCRIPT_PATH = Path(__file__).resolve()


def find_repo_root() -> Path:
    for parent in [SCRIPT_PATH.parent] + list(SCRIPT_PATH.parents[1:]):
        if (parent / "pyproject.toml").exists():
            return parent
    return SCRIPT_PATH.parents[1]


def find_main_repo_root(path: Path) -> Path:
    for candidate in [path] + list(path.parents):
        if candidate.name == "loc-treemap":
            return candidate
    return path


REPO_ROOT = find_repo_root()
MAIN_REPO_ROOT = find_main_repo_root(REPO_ROOT)
REPO_BASE = MAIN_REPO_ROOT.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import loc_treemap.loc_treemap as lt
from loc_treemap.analyzer import available_backends

DEFAULT_ROOTS = [
    REPO_BASE / "antipasta",
    REPO_BASE / "trackignore",
    REPO_BASE / "langchain",
    REPO_BASE / "langgraph",
]

DEFAULT_METRICS = ["sloc", "loc"]
DEFAULT_BACKENDS = list(available_backends().keys())


@dataclass
class BenchmarkResult:
    label: str
    backend: str
    repo: str
    metric: str
    metric_display: str
    duration_sec: float
    files: int
    total_value: int
    timestamp: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run loc-treemap benchmarks across repositories.")
    parser.add_argument(
        "roots",
        nargs="*",
        type=Path,
        default=DEFAULT_ROOTS,
        help="Repositories to benchmark (default: ../antipasta ../trackignore ../langchain ../langgraph)",
    )
    parser.add_argument(
        "--metrics",
        default=",".join(DEFAULT_METRICS),
        help="Comma-separated list of metrics to benchmark (default: sloc,loc).",
    )
    parser.add_argument(
        "--backends",
        default=",".join(DEFAULT_BACKENDS),
        help="Comma-separated list of backends to benchmark (default: radon,scc).",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=1,
        help="Number of times to repeat each benchmark to average the duration.",
    )
    parser.add_argument(
        "--label",
        default=os.environ.get("LOC_TREEMAP_BENCH_LABEL", "").strip() or "run",
        help="Label to store with results (default: 'run' or LOC_TREEMAP_BENCH_LABEL env).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional output path. Defaults to benchmarks/runs/<timestamp>-<label>.json",
    )
    parser.add_argument(
        "--min-lines",
        type=int,
        default=0,
        help="Minimum metric threshold to include files (default: 0).",
    )
    parser.add_argument(
        "--follow-symlinks",
        action="store_true",
        help="Follow symlinks during analysis (off by default).",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=0,
        help="Maximum directory depth to traverse (0 = unlimited).",
    )
    return parser.parse_args()


def ensure_run_directory(output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)


def analyze_once(
    root: Path,
    metric: str,
    *,
    backend: str,
    min_lines: int,
    follow_symlinks: bool,
    max_depth: int,
) -> tuple[pd.DataFrame, float, str, str]:
    start = time.perf_counter()
    df, metric_display, backend_used = lt.analyze_directory(
        root,
        metric=metric,
        min_lines=min_lines,
        excludes=None,
        follow_symlinks=follow_symlinks,
        max_depth=max_depth,
        backend=backend,
    )
    elapsed = time.perf_counter() - start
    return df, elapsed, backend_used, metric_display


def benchmark_repository(
    root: Path,
    metrics: Sequence[str],
    backends: Sequence[str],
    *,
    repeats: int,
    min_lines: int,
    follow_symlinks: bool,
    max_depth: int,
    label: str,
    timestamp_iso: str,
) -> list[BenchmarkResult]:
    results: list[BenchmarkResult] = []
    for backend in backends:
        backend = backend.lower()
        for metric in metrics:
            durations: list[float] = []
            df: pd.DataFrame | None = None
            metric_display = metric
            backend_used = backend
            success = True
            for _ in range(repeats):
                try:
                    df, duration, backend_used, metric_display = analyze_once(
                        root,
                        metric,
                        backend=backend,
                        min_lines=min_lines,
                        follow_symlinks=follow_symlinks,
                        max_depth=max_depth,
                    )
                except (RuntimeError, ValueError) as exc:
                    print(
                        f"warning: backend {backend} failed on {root} metric {metric}: {exc}"
                    )
                    success = False
                    break
                durations.append(duration)
            if not success or not durations:
                continue
            avg_duration = sum(durations) / len(durations)
            total_value = int(df["value"].sum()) if df is not None and not df.empty else 0
            files = int(len(df.index)) if df is not None else 0
            results.append(
                BenchmarkResult(
                    label=label,
                    backend=backend_used,
                    repo=str(root),
                    metric=metric,
                    metric_display=metric_display,
                    duration_sec=avg_duration,
                    files=files,
                    total_value=total_value,
                    timestamp=timestamp_iso,
                )
            )
    return results


def main() -> int:
    args = parse_args()
    metrics = [m.strip().lower() for m in args.metrics.split(",") if m.strip()]
    backends_input = [b.strip().lower() for b in args.backends.split(",") if b.strip()]
    available_backend_keys = set(available_backends().keys())
    backends: list[str] = []
    for backend in backends_input:
        if backend not in available_backend_keys:
            print(f"warning: skipping unknown backend '{backend}'")
            continue
        backends.append(backend)
    if not backends:
        print("error: no valid backends selected.")
        return 1
    now = datetime.now(UTC)
    timestamp_iso = now.isoformat(timespec="seconds")
    timestamp_token = now.strftime("%Y%m%dT%H%M%SZ")

    resolved_roots = []
    for root in args.roots:
        full = root.expanduser().resolve()
        if not full.exists():
            print(f"warning: skipping missing repository {full}")
            continue
        resolved_roots.append(full)

    if not resolved_roots:
        print("error: no valid repositories to benchmark.")
        return 1

    results: list[BenchmarkResult] = []
    for repo in resolved_roots:
        repo_results = benchmark_repository(
            repo,
            metrics,
            backends,
            repeats=max(1, args.repeats),
            min_lines=args.min_lines,
            follow_symlinks=args.follow_symlinks,
            max_depth=args.max_depth,
            label=args.label,
            timestamp_iso=timestamp_iso,
        )
        results.extend(repo_results)

    output_path = args.output
    if output_path is None:
        default_dir = Path("benchmarks/runs")
        output_path = default_dir / f"{timestamp_token}-{args.label}.json"
    ensure_run_directory(output_path)

    with output_path.open("w", encoding="utf-8") as f:
        json.dump([asdict(r) for r in results], f, indent=2)

    print(f"Wrote {output_path}")
    for r in results:
        print(
            f"{r.repo} ({r.backend}) [{r.metric}->{r.metric_display}] files={r.files} "
            f"total={r.total_value} duration={r.duration_sec:.2f}s label={r.label}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
