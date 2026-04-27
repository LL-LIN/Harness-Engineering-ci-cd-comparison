"""测试执行器模块"""

import os
import pytest
import time

from ci_engine.models import Step, Stage
from ci_engine.executor import execute_step, execute_stage, StepResult
from ci_engine.conditions import evaluate_condition


class TestExecuteStep:
    """测试步骤执行"""

    def test_execute_simple_command(self):
        """测试执行简单命令"""
        step = Step(name="test", cmd="echo Hello")
        result = execute_step(step, {"last_success": True}, "test_stage")

        assert isinstance(result, StepResult)
        assert result.success is True
        assert "Hello" in result.output

    def test_execute_failing_command(self):
        """测试执行失败命令"""
        step = Step(name="fail", cmd="exit 1")
        result = execute_step(step, {"last_success": True}, "test_stage")

        assert result.success is False
        assert result.return_code != 0

    def test_execute_with_workdir(self):
        """测试指定工作目录"""
        step = Step(name="pwd", cmd="echo %CD%" if os.name == 'nt' else "pwd", workdir=".")
        result = execute_step(step, {"last_success": True}, "test_stage")

        assert result.success is True

    def test_execute_with_env(self):
        """测试环境变量"""
        step = Step(
            name="env_test",
            cmd='echo %MY_TEST_VAR%' if os.name == 'nt' else 'echo $MY_TEST_VAR',
            env={"MY_TEST_VAR": "test_value"}
        )
        result = execute_step(step, {"last_success": True}, "test_stage")

        assert result.success is True
        assert "test_value" in result.output

    def test_execute_with_timeout(self):
        """测试超时"""
        # 使用不会输出乱码的方式测试超时
        if os.name == 'nt':
            cmd = "ping -n 100 127.0.0.1"
        else:
            cmd = "sleep 100"
        step = Step(
            name="timeout_test",
            cmd=cmd,
            timeout=2
        )
        result = execute_step(step, {"last_success": True}, "test_stage")

        assert result.success is False
        assert "超时" in result.error or "timeout" in result.error.lower()


class TestExecuteStage:
    """测试阶段执行"""

    def test_execute_stage_sequential(self):
        """测试串行执行阶段"""
        stage = Stage(
            name="test",
            parallel=False,
            steps=[
                Step(name="step1", cmd="echo Step1"),
                Step(name="step2", cmd="echo Step2"),
            ]
        )

        results = execute_stage(stage, {"last_success": True})

        assert len(results) == 2
        assert all(r.success for r in results)

    def test_execute_stage_parallel(self):
        """测试并行执行阶段"""
        stage = Stage(
            name="test",
            parallel=True,
            steps=[
                Step(name="step1", cmd="echo Parallel1"),
                Step(name="step2", cmd="echo Parallel2"),
            ]
        )

        results = execute_stage(stage, {"last_success": True})

        assert len(results) == 2
        assert all(r.success for r in results)


class TestConditions:
    """测试条件执行"""

    def test_success_condition(self):
        """测试 success() 条件"""
        assert evaluate_condition("success()", {"last_success": True}) is True
        assert evaluate_condition("success()", {"last_success": False}) is False

    def test_failure_condition(self):
        """测试 failure() 条件"""
        assert evaluate_condition("failure()", {"last_success": True}) is False
        assert evaluate_condition("failure()", {"last_success": False}) is True

    def test_always_condition(self):
        """测试 always() 条件"""
        assert evaluate_condition("always()", {"last_success": True}) is True
        assert evaluate_condition("always()", {"last_success": False}) is True

    def test_default_condition(self):
        """测试默认条件"""
        assert evaluate_condition("success()", {}) is True
