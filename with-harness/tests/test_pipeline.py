"""
Tests for pipeline execution engine (pipeline.py).

This module tests the execution engine to ensure stages and steps
are executed correctly in both sequential and parallel modes.
Includes Sprint 2 features: conditions, timeout, artifacts.
"""

import pytest
import subprocess
from mini_ci.pipeline import run_pipeline, execute_step, execute_stage_sequential, execute_stage_parallel
from mini_ci.models import Pipeline, Stage, Step
from mini_ci.logger import log


class TestExecuteStep:
    """Tests for the execute_step function."""

    def test_execute_simple_command(self):
        """Test executing a simple command."""
        step = Step(name="echo-test", cmd="echo Hello World")
        pipeline_state = {"success": True, "status": "success"}
        result = execute_step(step, "test-stage", pipeline_state)

        assert result["name"] == "echo-test"
        assert result["stage"] == "test-stage"
        assert result["returncode"] == 0
        assert result["success"] is True
        assert "Hello World" in result["stdout"]

    def test_execute_command_with_workdir(self, tmp_path):
        """Test executing a command with a custom workdir."""
        step = Step(name="pwd-test", cmd="echo %CD%" if subprocess.os.name == "nt" else "pwd", workdir=str(tmp_path))
        pipeline_state = {"success": True, "status": "success"}
        result = execute_step(step, "test-stage", pipeline_state)

        assert result["returncode"] == 0
        assert str(tmp_path) in result["stdout"]

    def test_execute_command_with_env(self):
        """Test executing a command with environment variables."""
        step = Step(
            name="env-test",
            cmd='echo %MY_VAR%' if subprocess.os.name == "nt" else 'echo $MY_VAR',
            env={"MY_VAR": "HelloFromEnv"}
        )
        pipeline_state = {"success": True, "status": "success"}
        result = execute_step(step, "test-stage", pipeline_state)

        assert result["returncode"] == 0
        assert "HelloFromEnv" in result["stdout"]

    def test_execute_failing_command(self):
        """Test executing a command that fails."""
        step = Step(name="fail-test", cmd="exit 1")
        pipeline_state = {"success": True, "status": "success"}
        result = execute_step(step, "test-stage", pipeline_state)

        assert result["returncode"] != 0
        assert result["success"] is False

    def test_execute_skipped_due_to_condition(self):
        """Test that step is skipped when condition not met."""
        step = Step(name="skip-test", cmd="echo Should Not Run", if_condition="success()")
        # Pipeline state indicates failure
        pipeline_state = {"success": False, "status": "failure"}
        result = execute_step(step, "test-stage", pipeline_state)

        assert result["skipped"] is True
        assert result["success"] is True  # Skipped steps are considered successful
        assert result["returncode"] == 0

    def test_execute_runs_with_always_condition(self):
        """Test that always() condition runs regardless of state."""
        step = Step(name="always-test", cmd="echo Always Runs", if_condition="always()")
        # Pipeline state indicates failure
        pipeline_state = {"success": False, "status": "failure"}
        result = execute_step(step, "test-stage", pipeline_state)

        assert result["skipped"] is False
        assert result["returncode"] == 0
        assert "Always Runs" in result["stdout"]


class TestExecuteStageSequential:
    """Tests for the execute_stage_sequential function."""

    def test_sequential_execution(self):
        """Test that steps are executed sequentially."""
        stage = Stage(
            name="seq-test",
            steps=[
                Step(name="step1", cmd="echo Step1"),
                Step(name="step2", cmd="echo Step2"),
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        results = execute_stage_sequential(stage, pipeline_state)

        assert len(results) == 2
        assert all(r["returncode"] == 0 for r in results)
        assert all(r["success"] is True for r in results)
        assert "Step1" in results[0]["stdout"]
        assert "Step2" in results[1]["stdout"]

    def test_sequential_condition_propagation(self):
        """Test that sequential steps see previous step results."""
        stage = Stage(
            name="seq-cond-test",
            steps=[
                Step(name="step1", cmd="echo Step1"),
                Step(name="step2", cmd="echo Step2", if_condition="failure()"),
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        results = execute_stage_sequential(stage, pipeline_state)

        assert len(results) == 2
        assert results[0]["success"] is True  # First step succeeds
        assert results[1]["skipped"] is True  # Second step skipped (failure() with success state)


class TestExecuteStageParallel:
    """Tests for the execute_stage_parallel function."""

    def test_parallel_execution(self):
        """Test that steps are executed in parallel."""
        stage = Stage(
            name="parallel-test",
            parallel=True,
            steps=[
                Step(name="pstep1", cmd="echo Parallel1"),
                Step(name="pstep2", cmd="echo Parallel2"),
                Step(name="pstep3", cmd="echo Parallel3"),
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        results = execute_stage_parallel(stage, pipeline_state)

        assert len(results) == 3
        assert all(r["returncode"] == 0 for r in results)
        assert all(r["success"] is True for r in results)

    def test_parallel_with_failure(self):
        """Test parallel execution when one step fails."""
        stage = Stage(
            name="parallel-fail",
            parallel=True,
            steps=[
                Step(name="success", cmd="echo Success"),
                Step(name="failure", cmd="exit 1"),
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        results = execute_stage_parallel(stage, pipeline_state)

        assert len(results) == 2
        # At least one should fail
        assert any(r["returncode"] != 0 for r in results)
        assert any(r["success"] is False for r in results)


class TestRunPipeline:
    """Tests for the run_pipeline function."""

    def test_run_simple_pipeline(self):
        """Test running a simple pipeline."""
        pipeline = Pipeline(
            name="test-pipeline",
            stages=[
                Stage(
                    name="build",
                    steps=[Step(name="b", cmd="echo Building")]
                ),
                Stage(
                    name="test",
                    steps=[Step(name="t", cmd="echo Testing")]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)

        assert exit_code == 0

    def test_run_pipeline_with_parallel_stage(self):
        """Test running a pipeline with a parallel stage."""
        pipeline = Pipeline(
            name="parallel-pipeline",
            stages=[
                Stage(
                    name="build",
                    steps=[Step(name="b", cmd="echo Build")]
                ),
                Stage(
                    name="test",
                    parallel=True,
                    steps=[
                        Step(name="t1", cmd="echo Test1"),
                        Step(name="t2", cmd="echo Test2"),
                    ]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)

        assert exit_code == 0

    def test_run_pipeline_with_failure(self):
        """Test running a pipeline that has a failing step."""
        pipeline = Pipeline(
            name="fail-pipeline",
            stages=[
                Stage(
                    name="build",
                    steps=[Step(name="b", cmd="exit 1")]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)

        assert exit_code != 0

    def test_run_pipeline_with_conditions(self):
        """Test running a pipeline with conditional steps."""
        pipeline = Pipeline(
            name="condition-pipeline",
            stages=[
                Stage(
                    name="build",
                    steps=[Step(name="b", cmd="echo Building")]
                ),
                Stage(
                    name="notify",
                    steps=[
                        Step(name="notify-success", cmd="echo Success", if_condition="success()"),
                        Step(name="notify-fail", cmd="echo Failed", if_condition="failure()"),
                    ]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)

        assert exit_code == 0
        # Both steps should have run (first succeeds, second is skipped)
