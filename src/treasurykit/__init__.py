"""
treasurykit: Utilities for finance and treasury specialists.
"""

from importlib import metadata as _metadata

__all__ = ["__version__"]


def _get_version() -> str:
    try:
        return _metadata.version("treasurykit")
    except _metadata.PackageNotFoundError:
        return "0.1.0"


__version__ = _get_version()