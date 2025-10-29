"""Generate a treemap visualization of your codebase based on the number of lines of code."""

from .__version__ import __version__, __version_info__
from .loc_treemap import analyze_directory, available_backends, available_metrics, detect_default_backend, main

__all__ = [
    "__version__",
    "__version_info__",
    "analyze_directory",
    "available_backends",
    "available_metrics",
    "detect_default_backend",
    "main",
]
