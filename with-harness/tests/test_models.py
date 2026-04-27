"""
Unit tests for data models (models.py).

This module tests the Step, Stage, and Pipeline dataclasses
to ensure they are correctly defined and initialized.
"""

import pytest
from mini_ci.models import Step, Stage, Pipeline


class TestStep:
    """Tests for the Step dataclass."""

    def test_step_creation_minimal(self):
        """Test creating a Step with only required fields."""
        step = Step(name="test-step", cmd="echo hello")
        assert step.name == "test-step"
        assert step.cmd == "echo hello"
        assert step.workdir == "."
        assert step.env == {}

    def test_step_creation_full(self):
        """Test creating a Step with all fields."""
        step = Step(
            name="test-step",
            cmd="echo hello",
            workdir="/tmp",
            env={"KEY": "value"}
        )
        assert step.name == "test-step"
        assert step.cmd == "echo hello"
        assert step.workdir == "/tmp"
        assert step.env == {"KEY": "value"}

    def test_step_defaults(self):
        """Test that default values are correctly applied."""
        step = Step(name="test", cmd="ls")
        assert step.workdir == "."
        assert step.env == {}


class TestStage:
    """Tests for the Stage dataclass."""

    def test_stage_creation_minimal(self):
        """Test creating a Stage with only required fields."""
        steps = [Step(name="step1", cmd="echo 1")]
        stage = Stage(name="build", steps=steps)
        assert stage.name == "build"
        assert len(stage.steps) == 1
        assert stage.parallel is False

    def test_stage_creation_with_parallel(self):
        """Test creating a Stage with parallel=True."""
        steps = [
            Step(name="step1", cmd="echo 1"),
            Step(name="step2", cmd="echo 2"),
        ]
        stage = Stage(name="test", steps=steps, parallel=True)
        assert stage.parallel is True
        assert len(stage.steps) == 2

    def test_stage_defaults(self):
        """Test that default values are correctly applied."""
        steps = [Step(name="s", cmd="c")]
        stage = Stage(name="s1", steps=steps)
        assert stage.parallel is False


class TestPipeline:
    """Tests for the Pipeline dataclass."""

    def test_pipeline_creation_empty(self):
        """Test creating an empty Pipeline."""
        pipeline = Pipeline()
        assert pipeline.name is None
        assert pipeline.stages == []

    def test_pipeline_creation_with_name(self):
        """Test creating a Pipeline with a name."""
        pipeline = Pipeline(name="my-pipeline")
        assert pipeline.name == "my-pipeline"
        assert pipeline.stages == []

    def test_pipeline_creation_with_stages(self):
        """Test creating a Pipeline with stages."""
        stages = [
            Stage(name="build", steps=[Step(name="b", cmd="build")]),
            Stage(name="test", steps=[Step(name="t", cmd="test")]),
        ]
        pipeline = Pipeline(name="ci", stages=stages)
        assert pipeline.name == "ci"
        assert len(pipeline.stages) == 2
        assert pipeline.stages[0].name == "build"
        assert pipeline.stages[1].name == "test"
