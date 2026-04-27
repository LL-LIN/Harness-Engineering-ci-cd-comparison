"""
Utility functions for Mini CI/CD Pipeline Engine.

This module provides common utility functions used across the package.
"""

from pathlib import Path
from typing import Optional


def normalize_path(path_str: str, base_path: Optional[Path] = None) -> Path:
    """
    Normalize a path string to a Path object.

    Handles relative paths by resolving them against the base path.
    Absolute paths are returned as-is.

    Args:
        path_str: The path string to normalize.
        base_path: Optional base path for resolving relative paths.

    Returns:
        Normalized Path object.
    """
    path = Path(path_str)

    if path.is_absolute():
        return path

    if base_path:
        return base_path / path

    return path.resolve()


def get_default_config_path() -> Path:
    """
    Get the default configuration file path.

    Returns:
        Path to the default configuration file (.ci-pipeline.yml).
    """
    return Path.cwd() / ".ci-pipeline.yml"
