"""
Tests for the validate command.

This module tests the configuration validation functionality.
"""

import tempfile
import pytest
from mini_ci.config import load_config, validate_config
from mini_ci.models import Pipeline, Stage, Step, Artifacts


class TestValidateConfig:
    """Test cases for validate_config function."""

    def test_valid_pipeline_no_errors(self):
        """Test that valid pipeline returns no errors."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="build", steps=[
                    Step(name="compile", cmd="make build")
                ])
            ]
        )
        errors = validate_config(pipeline)
        assert errors == []

    def test_missing_stages(self):
        """Test that missing stages is detected."""
        pipeline = Pipeline(name="test", stages=[])
        errors = validate_config(pipeline)
        assert len(errors) > 0
        assert "must have at least one stage" in errors[0]

    def test_duplicate_stage_names(self):
        """Test that duplicate stage names are detected."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="build", steps=[Step(name="s1", cmd="cmd1")]),
                Stage(name="build", steps=[Step(name="s2", cmd="cmd2")])
            ]
        )
        errors = validate_config(pipeline)
        assert any("not unique" in e for e in errors)

    def test_missing_step_name(self):
        """Test that missing step name is detected."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="build", steps=[
                    Step(name="", cmd="make build")  # Empty name
                ])
            ]
        )
        errors = validate_config(pipeline)
        assert any("valid 'name' field" in e for e in errors)

    def test_missing_step_cmd(self):
        """Test that missing step cmd is detected."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="build", steps=[
                    Step(name="compile", cmd="")  # Empty cmd
                ])
            ]
        )
        errors = validate_config(pipeline)
        assert any("valid 'cmd' field" in e for e in errors)

    def test_duplicate_step_names_in_stage(self):
        """Test that duplicate step names within stage are detected."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="build", steps=[
                    Step(name="compile", cmd="cmd1"),
                    Step(name="compile", cmd="cmd2")  # Duplicate
                ])
            ]
        )
        errors = validate_config(pipeline)
        assert any("not unique within stage" in e for e in errors)

    def test_invalid_condition(self):
        """Test that invalid condition is detected."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="build", steps=[
                    Step(name="compile", cmd="make build", if_condition="maybe()")
                ])
            ]
        )
        errors = validate_config(pipeline)
        assert any("Invalid 'if' value" in e for e in errors)

    def test_valid_conditions(self):
        """Test that valid conditions pass validation."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="test", steps=[
                    Step(name="s1", cmd="cmd1", if_condition="success()"),
                    Step(name="s2", cmd="cmd2", if_condition="failure()"),
                    Step(name="s3", cmd="cmd3", if_condition="always()")
                ])
            ]
        )
        errors = validate_config(pipeline)
        # Should not have condition-related errors
        assert not any("if" in e.lower() and "invalid" in e.lower() for e in errors)

    def test_invalid_timeout(self):
        """Test that invalid timeout is detected."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="build", steps=[
                    Step(name="compile", cmd="make build", timeout="10x")
                ])
            ]
        )
        errors = validate_config(pipeline)
        assert any("timeout" in e for e in errors)

    def test_valid_timeout_formats(self):
        """Test that valid timeout formats pass validation."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="test", steps=[
                    Step(name="s1", cmd="cmd1", timeout="300"),
                    Step(name="s2", cmd="cmd2", timeout="300s"),
                    Step(name="s3", cmd="cmd3", timeout="5m"),
                    Step(name="s4", cmd="cmd4", timeout="1h")
                ])
            ]
        )
        errors = validate_config(pipeline)
        # Should not have timeout-related errors
        assert not any("timeout" in e for e in errors)

    def test_invalid_artifacts_paths(self):
        """Test that invalid artifacts paths are detected."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="build", steps=[
                    Step(
                        name="compile",
                        cmd="make build",
                        artifacts=Artifacts(paths="not a list")  # Wrong type
                    )
                ])
            ]
        )
        # This would fail at model level, but let's test validation
        errors = validate_config(pipeline)
        assert any("paths" in e for e in errors)

    def test_empty_steps_list(self):
        """Test that empty steps list is detected."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="build", steps=[])
            ]
        )
        errors = validate_config(pipeline)
        assert any("non-empty list" in e for e in errors)

    def test_steps_not_a_list(self):
        """Test that non-list steps is detected."""
        pipeline = Pipeline(
            name="test",
            stages=[
                Stage(name="build", steps="not a list")  # Wrong type
            ]
        )
        # This would fail at model level, but let's test
        errors = validate_config(pipeline)
        assert any("must be a list" in e for e in errors)


class TestLoadConfig:
    """Test cases for load_config function validation."""

    def test_valid_yaml_loads(self):
        """Test that valid YAML loads without error."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            f.write("pipeline:\n")
            f.write("  name: test\n")
            f.write("  stages:\n")
            f.write("    - name: build\n")
            f.write("      steps:\n")
            f.write("        - name: compile\n")
            f.write("          cmd: make build\n")
            f.flush()

            pipeline = load_config(f.name)
            assert pipeline.name == "test"
            assert len(pipeline.stages) == 1

    def test_yaml_with_sprint2_features(self):
        """Test that Sprint 2 features load correctly."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            f.write("pipeline:\n")
            f.write("  name: sprint2-test\n")
            f.write("  stages:\n")
            f.write("    - name: build\n")
            f.write("      steps:\n")
            f.write("        - name: compile\n")
            f.write("          cmd: make build\n")
            f.write("          if: success()\n")
            f.write("          timeout: 5m\n")
            f.write("          artifacts:\n")
            f.write("            paths:\n")
            f.write("              - dist/\n")
            f.flush()

            pipeline = load_config(f.name)
            assert pipeline.name == "sprint2-test"
            step = pipeline.stages[0].steps[0]
            assert step.if_condition == "success()"
            assert step.timeout == "5m"
            assert step.artifacts is not None
            assert step.artifacts.paths == ["dist/"]
