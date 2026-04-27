"""
Tests for utils module (mini_ci/utils.py).

This module tests the utility functions for the Mini CI/CD Pipeline Engine.
"""

import os
import tempfile
from pathlib import Path

from mini_ci.utils import normalize_path, get_default_config_path


class TestNormalizePath:
    """Test the normalize_path function."""

    def test_absolute_path_returns_as_is(self):
        """Test that absolute paths are returned as-is."""
        abs_path = os.path.abspath("test.txt")
        result = normalize_path(abs_path)
        assert result == Path(abs_path)
        assert result.is_absolute()

    def test_relative_path_with_base_path(self):
        """Test that relative paths are resolved against base path."""
        base = Path("C:/projects")
        result = normalize_path("config/test.yml", base)
        expected = base / "config/test.yml"
        assert result == expected

    def test_relative_path_without_base_uses_cwd(self):
        """Test that relative paths without base are resolved to cwd."""
        result = normalize_path("test.yml")
        expected = Path.cwd() / "test.yml"
        assert result == expected
        assert result.is_absolute()

    def test_relative_path_with_dot(self):
        """Test relative path with ./ prefix."""
        base = Path("C:/projects/my-project")
        result = normalize_path("./config.yml", base)
        expected = base / "config.yml"
        assert result == expected

    def test_relative_path_with_parent(self):
        """Test relative path with ../ prefix."""
        base = Path("C:/projects/my-project")
        result = normalize_path("../other-project/file.yml", base)
        expected = base / "../other-project/file.yml"
        assert result == expected
        # Also verify the resolved path is correct
        assert result.resolve() == (base.parent / "other-project/file.yml").resolve()

    def test_empty_string_path(self):
        """Test with empty string path."""
        result = normalize_path("", Path("C:/base"))
        expected = Path("C:/base")
        assert result == expected

    def test_path_with_spaces(self):
        """Test path containing spaces."""
        base = Path("C:/my projects")
        result = normalize_path("test file.yml", base)
        expected = base / "test file.yml"
        assert result == expected

    def test_base_path_none_uses_cwd(self):
        """Test that None base path uses cwd."""
        result = normalize_path("test.txt", None)
        expected = Path.cwd() / "test.txt"
        assert result == expected


class TestGetDefaultConfigPath:
    """Test the get_default_config_path function."""

    def test_returns_correct_default_path(self):
        """Test that default config path is .ci-pipeline.yml in cwd."""
        result = get_default_config_path()
        expected = Path.cwd() / ".ci-pipeline.yml"
        assert result == expected

    def test_default_path_is_absolute(self):
        """Test that the default config path is absolute."""
        result = get_default_config_path()
        assert result.is_absolute()

    def test_default_path_filename(self):
        """Test that the default config path has correct filename."""
        result = get_default_config_path()
        assert result.name == ".ci-pipeline.yml"

    def test_default_path_parent_is_cwd(self):
        """Test that the default config path is in cwd."""
        result = get_default_config_path()
        assert result.parent == Path.cwd()
