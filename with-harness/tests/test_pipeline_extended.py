"""
Tests for Sprint 3 extended pipeline features (pipeline.py).

This module tests the extended pipeline functionality including:
- allow_failure: step failure doesn't affect pipeline result
- when: manual: steps that require manual confirmation
- depends_on: step dependency resolution and execution ordering
"""

import pytest
import os
import subprocess
from datetime import datetime
from mini_ci.pipeline import (
    run_pipeline,
    execute_step,
    execute_stage_sequential,
    execute_stage_parallel,
    resolve_step_order,
    validate_step_dependencies,
    should_execute_manual_step,
    prompt_manual_step
)
from mini_ci.models import Pipeline, Stage, Step


class TestAllowFailure:
    """Tests for the allow_failure feature."""

    def test_allow_failure_step_does_not_fail_pipeline(self):
        """Test that allow_failure=True step failure doesn't fail pipeline."""
        pipeline = Pipeline(
            name="allow-failure-test",
            stages=[
                Stage(
                    name="test",
                    steps=[
                        Step(name="failing-step", cmd="exit 1", allow_failure=True),
                        Step(name="success-step", cmd="echo success")
                    ]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)
        assert exit_code == 0  # Pipeline succeeds despite failing step

    def test_allow_failure_failing_step_result(self):
        """Test that allow_failure step returns success=True in result."""
        step = Step(name="fail-allowed", cmd="exit 1", allow_failure=True)
        pipeline_state = {"success": True, "status": "success"}
        result = execute_step(step, "test-stage", pipeline_state)

        assert result["success"] is True  # Success because allow_failure
        assert result["allow_failure"] is True
        assert result["returncode"] != 0

    def test_allow_failure_in_sequential_stage(self):
        """Test allow_failure in sequential stage execution."""
        stage = Stage(
            name="seq-allow-fail",
            steps=[
                Step(name="will-fail", cmd="exit 1", allow_failure=True),
                Step(name="will-succeed", cmd="echo success")
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        results = execute_stage_sequential(stage, pipeline_state)

        assert len(results) == 2
        assert results[0]["success"] is True  # allow_failure
        assert results[0]["allow_failure"] is True
        assert results[1]["success"] is True

    def test_non_allow_failure_step_fails_pipeline(self):
        """Test that normal step failure fails pipeline."""
        pipeline = Pipeline(
            name="normal-failure-test",
            stages=[
                Stage(
                    name="test",
                    steps=[
                        Step(name="failing-step", cmd="exit 1"),  # No allow_failure
                    ]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)
        assert exit_code != 0  # Pipeline fails


class TestWhenManual:
    """Tests for the when: manual feature."""

    def test_manual_step_skipped_with_env_var(self, monkeypatch):
        """Test that manual steps are skipped when MINI_CI_SKIP_MANUAL=true."""
        monkeypatch.setenv("MINI_CI_SKIP_MANUAL", "true")

        step = Step(name="manual-step", cmd="echo should not run", when="manual")
        pipeline_state = {"success": True, "status": "success"}
        result = execute_step(step, "test-stage", pipeline_state)

        assert result["skipped"] is True
        assert result["success"] is True
        assert "should not run" not in result["stdout"]

    def test_manual_step_confirmed_with_env_var(self, monkeypatch):
        """Test that manual steps execute when MINI_CI_CONFIRM_MANUAL=true."""
        monkeypatch.setenv("MINI_CI_CONFIRM_MANUAL", "true")
        monkeypatch.delenv("MINI_CI_SKIP_MANUAL", raising=False)

        step = Step(name="manual-step", cmd="echo manual executed", when="manual")
        pipeline_state = {"success": True, "status": "success"}
        result = execute_step(step, "test-stage", pipeline_state)

        assert result["skipped"] is False
        assert result["success"] is True
        assert "manual executed" in result["stdout"]

    def test_manual_step_in_pipeline_with_skip(self, monkeypatch):
        """Test manual step in full pipeline with skip env var."""
        monkeypatch.setenv("MINI_CI_SKIP_MANUAL", "true")

        pipeline = Pipeline(
            name="manual-pipeline",
            stages=[
                Stage(
                    name="build",
                    steps=[Step(name="b", cmd="echo building")]
                ),
                Stage(
                    name="deploy",
                    steps=[
                        Step(name="deploy-manual", cmd="echo deploying", when="manual")
                    ]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)
        assert exit_code == 0  # Pipeline succeeds with skipped manual step

    def test_should_execute_manual_step_skip_env(self, monkeypatch):
        """Test should_execute_manual_step with SKIP env var."""
        monkeypatch.setenv("MINI_CI_SKIP_MANUAL", "true")
        monkeypatch.delenv("MINI_CI_CONFIRM_MANUAL", raising=False)

        assert should_execute_manual_step("test-step") == "skip"

    def test_should_execute_manual_step_confirm_env(self, monkeypatch):
        """Test should_execute_manual_step with CONFIRM env var."""
        monkeypatch.delenv("MINI_CI_SKIP_MANUAL", raising=False)
        monkeypatch.setenv("MINI_CI_CONFIRM_MANUAL", "true")

        assert should_execute_manual_step("test-step") == "execute"

    def test_manual_step_defaults_to_skip_non_interactive(self, monkeypatch):
        """Test manual step defaults to skip in non-interactive environment."""
        monkeypatch.delenv("MINI_CI_SKIP_MANUAL", raising=False)
        monkeypatch.delenv("MINI_CI_CONFIRM_MANUAL", raising=False)

        # Mock stdin to be non-tty
        class MockStdin:
            def isatty(self):
                return False

        monkeypatch.setattr("sys.stdin", MockStdin())

        assert should_execute_manual_step("test-step") == "skip"


class TestDependsOn:
    """Tests for the depends_on feature."""

    def test_resolve_simple_dependency(self):
        """Test resolving simple step dependency."""
        steps = [
            Step(name="compile", cmd="echo compile"),
            Step(name="test", cmd="echo test", depends_on=["compile"])
        ]

        ordered = resolve_step_order(steps)

        assert ordered[0].name == "compile"
        assert ordered[1].name == "test"

    def test_resolve_multiple_dependencies(self):
        """Test resolving step with multiple dependencies."""
        steps = [
            Step(name="a", cmd="echo a"),
            Step(name="b", cmd="echo b"),
            Step(name="c", cmd="echo c", depends_on=["a", "b"])
        ]

        ordered = resolve_step_order(steps)

        # a and b should come before c
        assert ordered[0].name in ("a", "b")
        assert ordered[1].name in ("a", "b")
        assert ordered[2].name == "c"

    def test_circular_dependency_detection(self):
        """Test that circular dependencies are detected."""
        steps = [
            Step(name="a", cmd="echo a", depends_on=["b"]),
            Step(name="b", cmd="echo b", depends_on=["a"])
        ]

        with pytest.raises(ValueError, match="Circular dependency"):
            resolve_step_order(steps)

    def test_depends_on_unknown_step(self):
        """Test validation catches unknown step in depends_on."""
        steps = [
            Step(name="a", cmd="echo a", depends_on=["nonexistent"])
        ]

        errors = validate_step_dependencies(steps, "test-stage")
        assert len(errors) > 0
        assert "nonexistent" in errors[0]

    def test_depends_on_skips_when_dependency_fails(self):
        """Test that step is skipped when dependency fails."""
        stage = Stage(
            name="dep-test",
            steps=[
                Step(name="fails", cmd="exit 1"),
                Step(name="depends", cmd="echo should skip", depends_on=["fails"])
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        results = execute_stage_sequential(stage, pipeline_state)

        assert len(results) == 2
        assert results[0]["success"] is False  # fails step
        assert results[1]["skipped"] is True  # depends step skipped
        assert results[1]["success"] is True  # Skipped = success

    def test_depends_on_with_allow_failure(self):
        """Test depends_on with allow_failure dependency."""
        stage = Stage(
            name="dep-allow-fail",
            steps=[
                Step(name="fails-allowed", cmd="exit 1", allow_failure=True),
                Step(name="depends", cmd="echo runs", depends_on=["fails-allowed"])
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        results = execute_stage_sequential(stage, pipeline_state)

        assert len(results) == 2
        assert results[0]["success"] is True  # allow_failure
        assert results[1]["skipped"] is False  # Should run
        assert results[1]["success"] is True

    def test_execute_stage_with_dependencies(self):
        """Test full stage execution with dependencies."""
        stage = Stage(
            name="complex-deps",
            steps=[
                Step(name="b", cmd="echo b"),
                Step(name="a", cmd="echo a", depends_on=["c"]),
                Step(name="c", cmd="echo c")
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        results = execute_stage_sequential(stage, pipeline_state)

        assert len(results) == 3
        # Check execution order: c before a
        c_index = next(i for i, r in enumerate(results) if r["name"] == "c")
        a_index = next(i for i, r in enumerate(results) if r["name"] == "a")
        assert c_index < a_index

    def test_validate_step_dependencies_no_errors(self):
        """Test validation passes with valid dependencies."""
        steps = [
            Step(name="a", cmd="echo a"),
            Step(name="b", cmd="echo b", depends_on=["a"])
        ]

        errors = validate_step_dependencies(steps, "test-stage")
        assert len(errors) == 0

    def test_validate_no_dependencies(self):
        """Test validation with no dependencies."""
        steps = [
            Step(name="a", cmd="echo a"),
            Step(name="b", cmd="echo b")
        ]

        errors = validate_step_dependencies(steps, "test-stage")
        assert len(errors) == 0


class TestIntegrationExtendedFeatures:
    """Integration tests combining extended features."""

    def test_pipeline_with_all_sprint3_features(self, monkeypatch, tmp_path):
        """Test a pipeline using all Sprint 3 features together."""
        monkeypatch.setenv("MINI_CI_SKIP_MANUAL", "true")

        # Create a script file for the test
        script = tmp_path / "test_script.bat"
        script.write_text("@echo test output")

        pipeline = Pipeline(
            name="sprint3-integration",
            stages=[
                Stage(
                    name="build",
                    steps=[
                        Step(name="compile", cmd="echo compiling"),
                        Step(name="optional-check", cmd="exit 1", allow_failure=True)
                    ]
                ),
                Stage(
                    name="test",
                    steps=[
                        Step(name="run-tests", cmd=f"call {script}", depends_on=["compile"]),
                        Step(name="manual-verify", cmd="echo verified", when="manual", depends_on=["run-tests"])
                    ]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)
        assert exit_code == 0

    def test_depends_on_in_parallel_stage(self):
        """Test depends_on works in parallel stage (sequential order within)."""
        stage = Stage(
            name="parallel-deps",
            parallel=True,
            steps=[
                Step(name="first", cmd="echo first"),
                Step(name="second", cmd="echo second", depends_on=["first"])
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        results = execute_stage_parallel(stage, pipeline_state)

        assert len(results) == 2
        # Check that both executed
        assert all(r["success"] for r in results)

    def test_prompt_manual_step_user_confirms(self, monkeypatch):
        """Test prompt_manual_step when user confirms (presses Enter)."""
        # Mock input to return empty string (user pressed Enter)
        monkeypatch.setattr("builtins.input", lambda _: "")
        result = prompt_manual_step("test-step", "test-stage")
        assert result is True

    def test_prompt_manual_step_user_skips(self, monkeypatch):
        """Test prompt_manual_step when user types 'skip'."""
        monkeypatch.setattr("builtins.input", lambda _: "skip")
        result = prompt_manual_step("test-step", "test-stage")
        assert result is False

    def test_prompt_manual_step_eof_error(self, monkeypatch):
        """Test prompt_manual_step when EOFError occurs."""
        def mock_input(*args):
            raise EOFError()
        monkeypatch.setattr("builtins.input", mock_input)
        result = prompt_manual_step("test-step", "test-stage")
        assert result is False

    def test_should_execute_manual_step_interactive(self, monkeypatch):
        """Test should_execute_manual_step in interactive mode (no env vars)."""
        monkeypatch.delenv("MINI_CI_SKIP_MANUAL", raising=False)
        monkeypatch.delenv("MINI_CI_CONFIRM_MANUAL", raising=False)

        # Mock stdin to be a tty
        class MockStdin:
            def isatty(self):
                return True
        monkeypatch.setattr("sys.stdin", MockStdin())

        result = should_execute_manual_step("test-step")
        assert result == "prompt"

    def test_run_pipeline_without_name(self):
        """Test run_pipeline with unnamed pipeline (line 194)."""
        pipeline = Pipeline(
            name=None,  # No name
            stages=[
                Stage(
                    name="test",
                    steps=[Step(name="echo", cmd="echo hello")]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)
        assert exit_code == 0

    def test_run_pipeline_report_generation_failure(self, monkeypatch):
        """Test report generation failure handling (lines 299-300)."""
        from mini_ci import reporter

        # Mock generate_report to raise an exception
        def mock_generate(*args, **kwargs):
            raise Exception("Mock report error")

        monkeypatch.setattr(reporter, "generate_report", mock_generate)

        pipeline = Pipeline(
            name="report-test",
            stages=[
                Stage(
                    name="test",
                    steps=[Step(name="echo", cmd="echo hello")]
                )
            ]
        )

        # Should not raise, just log warning
        exit_code = run_pipeline(pipeline)
        assert exit_code == 0

    def test_circular_dependency_in_sequential_stage(self):
        """Test circular dependency handling in sequential stage (lines 324-341)."""
        stage = Stage(
            name="circular-seq",
            steps=[
                Step(name="a", cmd="echo a", depends_on=["b"]),
                Step(name="b", cmd="echo b", depends_on=["a"])
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        # This should handle the circular dependency error
        results = execute_stage_sequential(stage, pipeline_state)

        # All results should indicate failure
        assert len(results) == 2
        assert all(not r["success"] for r in results)

    def test_circular_dependency_in_parallel_stage(self):
        """Test circular dependency handling in parallel stage (lines 404-420)."""
        stage = Stage(
            name="circular-par",
            parallel=True,
            steps=[
                Step(name="x", cmd="echo x", depends_on=["y"]),
                Step(name="y", cmd="echo y", depends_on=["x"])
            ]
        )
        pipeline_state = {"success": True, "status": "success"}

        # This should handle the circular dependency error
        results = execute_stage_parallel(stage, pipeline_state)

        # All results should indicate failure
        assert len(results) == 2
        assert all(not r["success"] for r in results)

    def test_timeout_parsing_error(self):
        """Test timeout parsing error handling (lines 541-546)."""
        step = Step(name="bad-timeout", cmd="echo test", timeout="invalid-format")
        pipeline_state = {"success": True, "status": "success"}

        result = execute_step(step, "test-stage", pipeline_state)

        assert result["success"] is False
        assert result["returncode"] == -1
        assert "timeout" in result["stderr"].lower() or "invalid" in result["stderr"].lower()

    def test_step_with_timeout(self):
        """Test step execution with timeout."""
        # Create a step that sleeps longer than the timeout
        step = Step(name="timeout-step", cmd="sleep 10", timeout="1s")
        pipeline_state = {"success": True, "status": "success"}

        result = execute_step(step, "test-stage", pipeline_state)

        # Step should be timed out
        assert result["timed_out"] is True
        assert result["success"] is False

    def test_step_with_artifacts(self, tmp_path):
        """Test artifact collection after successful step (lines 637-644)."""
        # Create a test file
        test_file = tmp_path / "test_artifact.txt"
        test_file.write_text("test content")

        # Create a step that creates the artifact
        step = Step(
            name="artifact-step",
            cmd=f"echo test > \"{test_file}\"",
            artifacts=type("Artifacts", (), {"paths": [str(test_file)]})(),
            workdir=str(tmp_path)
        )
        pipeline_state = {"success": True, "status": "success"}

        result = execute_step(step, "test-stage", pipeline_state)

        assert result["success"] is True

    def test_execute_step_exception_handling(self, monkeypatch):
        """Test exception handling in execute_step (lines 666-669)."""
        # Mock subprocess.Popen to raise an exception
        def mock_popen(*args, **kwargs):
            raise OSError("Mock OS error")

        monkeypatch.setattr("subprocess.Popen", mock_popen)

        step = Step(name="exception-step", cmd="echo test")
        pipeline_state = {"success": True, "status": "success"}

        result = execute_step(step, "test-stage", pipeline_state)

        assert result["success"] is False
        assert result["returncode"] == -1
        assert "Mock OS error" in result["stderr"]
