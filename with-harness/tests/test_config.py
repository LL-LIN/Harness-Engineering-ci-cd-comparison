"""
Unit tests for configuration loading (config.py).

This module tests the load_config function to ensure YAML
configuration files are correctly parsed into Pipeline objects.
"""

import pytest
import yaml
from pathlib import Path
import tempfile
import os

from mini_ci.config import load_config
from mini_ci.models import Pipeline, Stage, Step


class TestLoadConfig:
    """Tests for the load_config function."""

    def test_load_valid_config(self):
        """Test loading a valid configuration file."""
        config = {
            "pipeline": {
                "name": "test-pipeline",
                "stages": [
                    {
                        "name": "build",
                        "steps": [
                            {"name": "compile", "cmd": "echo compiling"}
                        ]
                    }
                ]
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            yaml.dump(config, f)
            temp_path = f.name

        try:
            pipeline = load_config(temp_path)
            assert pipeline.name == "test-pipeline"
            assert len(pipeline.stages) == 1
            assert pipeline.stages[0].name == "build"
        finally:
            os.unlink(temp_path)

    def test_load_config_with_parallel(self):
        """Test loading a config with parallel stage."""
        config = {
            "pipeline": {
                "stages": [
                    {
                        "name": "test",
                        "parallel": True,
                        "steps": [
                            {"name": "test1", "cmd": "echo test1"},
                            {"name": "test2", "cmd": "echo test2"}
                        ]
                    }
                ]
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            yaml.dump(config, f)
            temp_path = f.name

        try:
            pipeline = load_config(temp_path)
            assert pipeline.stages[0].parallel is True
            assert len(pipeline.stages[0].steps) == 2
        finally:
            os.unlink(temp_path)

    def test_load_config_with_env(self):
        """Test loading a config with environment variables."""
        config = {
            "pipeline": {
                "stages": [
                    {
                        "name": "deploy",
                        "steps": [
                            {
                                "name": "deploy",
                                "cmd": "deploy.sh",
                                "env": {"TARGET": "production"}
                            }
                        ]
                    }
                ]
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            yaml.dump(config, f)
            temp_path = f.name

        try:
            pipeline = load_config(temp_path)
            step = pipeline.stages[0].steps[0]
            assert step.env == {"TARGET": "production"}
        finally:
            os.unlink(temp_path)

    def test_load_config_with_workdir(self):
        """Test loading a config with custom workdir."""
        config = {
            "pipeline": {
                "stages": [
                    {
                        "name": "build",
                        "steps": [
                            {
                                "name": "build",
                                "cmd": "make",
                                "workdir": "/tmp"
                            }
                        ]
                    }
                ]
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            yaml.dump(config, f)
            temp_path = f.name

        try:
            pipeline = load_config(temp_path)
            step = pipeline.stages[0].steps[0]
            assert step.workdir == "/tmp"
        finally:
            os.unlink(temp_path)

    def test_load_config_file_not_found(self):
        """Test loading a non-existent configuration file."""
        with pytest.raises(FileNotFoundError):
            load_config("non-existent-file.yml")

    def test_load_config_invalid_yaml(self):
        """Test loading an invalid YAML file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            f.write("invalid: [yaml: structure")
            temp_path = f.name

        try:
            with pytest.raises(yaml.YAMLError):
                load_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_load_config_missing_stage_name(self):
        """Test loading a config with missing stage name."""
        config = {
            "pipeline": {
                "stages": [
                    {
                        "steps": [
                            {"name": "test", "cmd": "echo test"}
                        ]
                    }
                ]
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            yaml.dump(config, f)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="must have a 'name' field"):
                load_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_load_config_missing_step_name(self):
        """Test loading a config with missing step name."""
        config = {
            "pipeline": {
                "stages": [
                    {
                        "name": "build",
                        "steps": [
                            {"cmd": "echo test"}
                        ]
                    }
                ]
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            yaml.dump(config, f)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="must have a 'name' field"):
                load_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_load_config_missing_step_cmd(self):
        """Test loading a config with missing step cmd."""
        config = {
            "pipeline": {
                "stages": [
                    {
                        "name": "build",
                        "steps": [
                            {"name": "test"}
                        ]
                    }
                ]
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            yaml.dump(config, f)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="must have a 'cmd' field"):
                load_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_load_config_default_values(self):
        """Test that default values are applied correctly."""
        config = {
            "pipeline": {
                "stages": [
                    {
                        "name": "simple",
                        "steps": [
                            {"name": "step", "cmd": "echo hello"}
                        ]
                    }
                ]
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            yaml.dump(config, f)
            temp_path = f.name

        try:
            pipeline = load_config(temp_path)
            step = pipeline.stages[0].steps[0]
            assert step.workdir == "."
            assert step.env == {}
            assert pipeline.stages[0].parallel is False
        finally:
            os.unlink(temp_path)
