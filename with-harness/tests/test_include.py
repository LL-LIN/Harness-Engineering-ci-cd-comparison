"""
Tests for include module (include.py).

This module tests the include functionality for loading and merging
sub-pipeline configurations from include directives.
"""

import pytest
import yaml
from pathlib import Path
import tempfile
import os

from mini_ci.include import load_included_pipeline, merge_pipeline_config
from mini_ci.config import load_config


class TestLoadIncludedPipeline:
    """Tests for the load_included_pipeline function."""

    def test_load_simple_include(self, tmp_path):
        """Test loading a simple include file."""
        # Create an include file
        include_file = tmp_path / "included.yml"
        include_config = {
            "pipeline": {
                "stages": [
                    {
                        "name": "included-stage",
                        "steps": [
                            {"name": "included-step", "cmd": "echo included"}
                        ]
                    }
                ]
            }
        }
        with open(include_file, 'w') as f:
            yaml.dump(include_config, f)

        visited = set()
        stages = load_included_pipeline(include_file, tmp_path, visited, depth=1)

        assert len(stages) == 1
        assert stages[0]["name"] == "included-stage"
        assert len(stages[0]["steps"]) == 1
        assert stages[0]["steps"][0]["name"] == "included-step"

    def test_load_nonexistent_file(self, tmp_path):
        """Test loading a non-existent include file raises FileNotFoundError."""
        nonexistent = tmp_path / "nonexistent.yml"
        visited = set()

        with pytest.raises(FileNotFoundError):
            load_included_pipeline(nonexistent, tmp_path, visited, depth=1)

    def test_nested_includes(self, tmp_path):
        """Test loading nested includes."""
        # Create inner include
        inner_file = tmp_path / "inner.yml"
        inner_config = {
            "pipeline": {
                "stages": [
                    {
                        "name": "inner-stage",
                        "steps": [
                            {"name": "inner-step", "cmd": "echo inner"}
                        ]
                    }
                ]
            }
        }
        with open(inner_file, 'w') as f:
            yaml.dump(inner_config, f)

        # Create outer include that includes inner
        outer_file = tmp_path / "outer.yml"
        outer_config = {
            "pipeline": {
                "include": ["inner.yml"],
                "stages": [
                    {
                        "name": "outer-stage",
                        "steps": [
                            {"name": "outer-step", "cmd": "echo outer"}
                        ]
                    }
                ]
            }
        }
        with open(outer_file, 'w') as f:
            yaml.dump(outer_config, f)

        visited = set()
        stages = load_included_pipeline(outer_file, tmp_path, visited, depth=1)

        # Should have inner-stage first, then outer-stage
        assert len(stages) == 2
        assert stages[0]["name"] == "inner-stage"
        assert stages[1]["name"] == "outer-stage"

    def test_circular_include_detection(self, tmp_path):
        """Test that circular includes are detected."""
        # Create file A that includes B
        file_a = tmp_path / "a.yml"
        config_a = {
            "pipeline": {
                "include": ["b.yml"],
                "stages": [
                    {
                        "name": "stage-a",
                        "steps": [{"name": "step-a", "cmd": "echo a"}]
                    }
                ]
            }
        }
        with open(file_a, 'w') as f:
            yaml.dump(config_a, f)

        # Create file B that includes A (circular)
        file_b = tmp_path / "b.yml"
        config_b = {
            "pipeline": {
                "include": ["a.yml"],
                "stages": [
                    {
                        "name": "stage-b",
                        "steps": [{"name": "step-b", "cmd": "echo b"}]
                    }
                ]
            }
        }
        with open(file_b, 'w') as f:
            yaml.dump(config_b, f)

        visited = set()
        with pytest.raises(ValueError, match="Circular include detected"):
            load_included_pipeline(file_a, tmp_path, visited, depth=1)

    def test_max_depth_exceeded(self, tmp_path):
        """Test that max include depth is enforced."""
        # Create a chain of includes that exceeds MAX_INCLUDE_DEPTH (5)
        files = []
        for i in range(6):
            file_path = tmp_path / f"level{i}.yml"
            if i < 5:
                config = {
                    "pipeline": {
                        "include": [f"level{i+1}.yml"],
                        "stages": [
                            {
                                "name": f"stage-{i}",
                                "steps": [{"name": f"step-{i}", "cmd": f"echo {i}"}]
                            }
                        ]
                    }
                }
            else:
                # Last file has no include
                config = {
                    "pipeline": {
                        "stages": [
                            {
                                "name": f"stage-{i}",
                                "steps": [{"name": f"step-{i}", "cmd": f"echo {i}"}]
                            }
                        ]
                    }
                }
            with open(file_path, 'w') as f:
                yaml.dump(config, f)
            files.append(file_path)

        visited = set()
        with pytest.raises(ValueError, match="Maximum include recursion depth"):
            load_included_pipeline(files[0], tmp_path, visited, depth=1)


class TestMergePipelineConfig:
    """Tests for the merge_pipeline_config function."""

    def test_merge_simple_include(self, tmp_path):
        """Test merging a simple include into main config."""
        # Create include file
        include_file = tmp_path / "build-steps.yml"
        include_config = {
            "pipeline": {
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
        with open(include_file, 'w') as f:
            yaml.dump(include_config, f)

        # Create main config with include
        main_config = {
            "pipeline": {
                "name": "main-pipeline",
                "include": ["build-steps.yml"],
                "stages": [
                    {
                        "name": "deploy",
                        "steps": [
                            {"name": "deploy", "cmd": "echo deploying"}
                        ]
                    }
                ]
            }
        }

        merged = merge_pipeline_config(main_config, tmp_path)

        # Included stages should come first
        stages = merged["pipeline"]["stages"]
        assert len(stages) == 2
        assert stages[0]["name"] == "build"  # Included
        assert stages[1]["name"] == "deploy"  # Main

    def test_duplicate_stage_names_after_merge(self, tmp_path):
        """Test that duplicate stage names after merge are rejected."""
        # Create include with stage "build"
        include_file = tmp_path / "included.yml"
        include_config = {
            "pipeline": {
                "stages": [
                    {
                        "name": "build",
                        "steps": [{"name": "step1", "cmd": "echo 1"}]
                    }
                ]
            }
        }
        with open(include_file, 'w') as f:
            yaml.dump(include_config, f)

        # Main config also has stage "build"
        main_config = {
            "pipeline": {
                "include": ["included.yml"],
                "stages": [
                    {
                        "name": "build",  # Duplicate!
                        "steps": [{"name": "step2", "cmd": "echo 2"}]
                    }
                ]
            }
        }

        with pytest.raises(ValueError, match="Duplicate stage names"):
            merge_pipeline_config(main_config, tmp_path)

    def test_merge_without_include(self):
        """Test that config without include is unchanged."""
        main_config = {
            "pipeline": {
                "name": "test",
                "stages": [
                    {
                        "name": "build",
                        "steps": [{"name": "b", "cmd": "echo b"}]
                    }
                ]
            }
        }

        result = merge_pipeline_config(main_config, Path("."))

        assert result == main_config

    def test_multiple_includes(self, tmp_path):
        """Test merging multiple include files."""
        # Create first include
        include1 = tmp_path / "include1.yml"
        config1 = {
            "pipeline": {
                "stages": [
                    {
                        "name": "stage1",
                        "steps": [{"name": "step1", "cmd": "echo 1"}]
                    }
                ]
            }
        }
        with open(include1, 'w') as f:
            yaml.dump(config1, f)

        # Create second include
        include2 = tmp_path / "include2.yml"
        config2 = {
            "pipeline": {
                "stages": [
                    {
                        "name": "stage2",
                        "steps": [{"name": "step2", "cmd": "echo 2"}]
                    }
                ]
            }
        }
        with open(include2, 'w') as f:
            yaml.dump(config2, f)

        # Main config includes both
        main_config = {
            "pipeline": {
                "include": ["include1.yml", "include2.yml"],
                "stages": [
                    {
                        "name": "stage3",
                        "steps": [{"name": "step3", "cmd": "echo 3"}]
                    }
                ]
            }
        }

        merged = merge_pipeline_config(main_config, tmp_path)

        stages = merged["pipeline"]["stages"]
        assert len(stages) == 3
        assert stages[0]["name"] == "stage1"
        assert stages[1]["name"] == "stage2"
        assert stages[2]["name"] == "stage3"


class TestIntegrationWithConfig:
    """Integration tests with config module."""

    def test_load_config_with_include(self, tmp_path):
        """Test loading a config file that uses include."""
        # Create include file
        include_file = tmp_path / "included.yml"
        include_config = {
            "pipeline": {
                "stages": [
                    {
                        "name": "included-stage",
                        "steps": [
                            {"name": "included-step", "cmd": "echo included"}
                        ]
                    }
                ]
            }
        }
        with open(include_file, 'w') as f:
            yaml.dump(include_config, f)

        # Create main config
        main_config = {
            "pipeline": {
                "name": "test-pipeline",
                "include": ["included.yml"],
                "stages": [
                    {
                        "name": "main-stage",
                        "steps": [
                            {"name": "main-step", "cmd": "echo main"}
                        ]
                    }
                ]
            }
        }
        main_file = tmp_path / "main.yml"
        with open(main_file, 'w') as f:
            yaml.dump(main_config, f)

        # Load config - this should process includes
        pipeline = load_config(str(main_file))

        assert pipeline.name == "test-pipeline"
        assert len(pipeline.stages) == 2
        assert pipeline.stages[0].name == "included-stage"
        assert pipeline.stages[1].name == "main-stage"
