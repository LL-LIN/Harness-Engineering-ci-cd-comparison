"""
Tests for the artifacts module.

This module tests the artifacts collection functions.
"""

import os
import tempfile
import shutil
from pathlib import Path
from mini_ci.artifacts import get_artifacts_base_dir, get_artifact_path, collect_artifacts
from mini_ci.models import Step, Artifacts


class TestGetArtifactsBaseDir:
    """Test cases for get_artifacts_base_dir function."""

    def test_default_returns_cwd_artifacts(self, monkeypatch):
        """Test default returns ./artifacts."""
        monkeypatch.delenv("MINI_CI_ARTIFACTS_DIR", raising=False)
        result = get_artifacts_base_dir()
        assert result == Path.cwd() / "artifacts"

    def test_env_var_overrides_default(self, monkeypatch):
        """Test MINI_CI_ARTIFACTS_DIR env var overrides default."""
        monkeypatch.setenv("MINI_CI_ARTIFACTS_DIR", "/custom/artifacts")
        result = get_artifacts_base_dir()
        assert result == Path("/custom/artifacts")


class TestGetArtifactPath:
    """Test cases for get_artifact_path function."""

    def test_returns_correct_path(self, monkeypatch):
        """Test that path is correctly formatted."""
        monkeypatch.delenv("MINI_CI_ARTIFACTS_DIR", raising=False)
        result = get_artifact_path("build", "compile")
        expected = Path.cwd() / "artifacts" / "build" / "compile"
        assert result == expected


class TestCollectArtifacts:
    """Test cases for collect_artifacts function."""

    def test_collect_single_file(self):
        """Test collecting a single file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create a test file
            test_file = tmpdir / "test.txt"
            test_file.write_text("Hello, World!")

            # Create step with artifacts config
            step = Step(
                name="test-step",
                cmd="echo test",
                artifacts=Artifacts(paths=["test.txt"])
            )

            # Collect artifacts
            workdir = tmpdir
            collected = collect_artifacts(step, "test-stage", workdir)

            # Check that artifact was collected
            artifact_dir = get_artifacts_base_dir() / "test-stage" / "test-step"
            assert artifact_dir.exists()
            assert (artifact_dir / "test.txt").exists()
            assert len(collected) == 1

    def test_collect_directory(self):
        """Test collecting a directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create a test directory with files
            test_dir = tmpdir / "dist"
            test_dir.mkdir()
            (test_dir / "app.bin").write_text("binary")
            (test_dir / "version.txt").write_text("1.0")

            # Create step with artifacts config
            step = Step(
                name="build-step",
                cmd="echo build",
                artifacts=Artifacts(paths=["dist/"])
            )

            # Collect artifacts
            workdir = tmpdir
            collected = collect_artifacts(step, "build-stage", workdir)

            # Check that artifact was collected
            artifact_dir = get_artifacts_base_dir() / "build-stage" / "build-step"
            assert artifact_dir.exists()
            assert (artifact_dir / "dist").exists()
            assert (artifact_dir / "dist" / "app.bin").exists()
            assert len(collected) == 1

    def test_collect_glob_pattern(self):
        """Test collecting files with glob pattern."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create test files
            (tmpdir / "test1.log").write_text("log1")
            (tmpdir / "test2.log").write_text("log2")
            (tmpdir / "test.txt").write_text("txt")

            # Create step with artifacts config
            step = Step(
                name="log-step",
                cmd="echo logs",
                artifacts=Artifacts(paths=["*.log"])
            )

            # Collect artifacts
            workdir = tmpdir
            collected = collect_artifacts(step, "log-stage", workdir)

            # Check that artifacts were collected
            artifact_dir = get_artifacts_base_dir() / "log-stage" / "log-step"
            assert artifact_dir.exists()
            assert (artifact_dir / "test1.log").exists()
            assert (artifact_dir / "test2.log").exists()
            assert not (artifact_dir / "test.txt").exists()

    def test_no_artifacts_config(self):
        """Test that None artifacts config returns empty list."""
        step = Step(name="test-step", cmd="echo test")
        result = collect_artifacts(step, "test-stage", Path("."))
        assert result == []

    def test_nonexistent_path_logs_warning(self):
        """Test that nonexistent paths log warning but don't fail."""
        step = Step(
            name="test-step",
            cmd="echo test",
            artifacts=Artifacts(paths=["nonexistent.txt"])
        )
        result = collect_artifacts(step, "test-stage", Path("."))
        # Should return empty list (no files collected)
        assert result == []

    def test_artifact_dir_created_automatically(self):
        """Test that artifact directory is created if not exists."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create a test file
            test_file = tmpdir / "output.txt"
            test_file.write_text("output")

            # Create step
            step = Step(
                name="test-step",
                cmd="echo test",
                artifacts=Artifacts(paths=["output.txt"])
            )

            # Collect artifacts
            collect_artifacts(step, "new-stage", tmpdir)

            # Check directory was created
            artifact_dir = get_artifacts_base_dir() / "new-stage" / "test-step"
            assert artifact_dir.exists()
