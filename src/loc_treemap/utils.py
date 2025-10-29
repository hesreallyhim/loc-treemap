"""Shared utilities for loc-treemap."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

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


def should_exclude(rel_path: Path, excludes: set[str]) -> bool:
    """Return True if any component of the relative path is in the exclude set."""
    return any(part in excludes for part in rel_path.parts)


def iter_python_files(
    root: Path,
    *,
    excludes: Iterable[str],
    follow_symlinks: bool,
    max_depth: int,
) -> Iterable[tuple[Path, int]]:
    """Iterate over Python files in directory tree with filtering."""
    exclude_set = set(excludes)
    root = root.resolve()
    stack: list[tuple[Path, int]] = [(root, 0)]
    while stack:
        current, depth = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    name = entry.name
                    if name in exclude_set:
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
