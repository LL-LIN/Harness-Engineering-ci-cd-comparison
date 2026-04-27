"""测试流水线主引擎"""

import pytest
from unittest.mock import patch, MagicMock

from ci_engine.models import Pipeline, Stage, Step
from ci_engine.pipeline import run_pipeline, PipelineResult


class TestRunPipeline:
    """测试流水线执行"""

    def test_run_simple_pipeline(self):
        """测试运行简单流水线"""
        pipeline = Pipeline(
            name="Test Pipeline",
            stages=[
                Stage(
                    name="build",
                    steps=[
                        Step(name="echo", cmd="echo Hello")
                    ]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)
        assert exit_code == 0

    def test_run_pipeline_with_failure(self):
        """测试运行有失败的流水线"""
        pipeline = Pipeline(
            name="Test Pipeline",
            stages=[
                Stage(
                    name="build",
                    steps=[
                        Step(name="fail", cmd="exit 1")
                    ]
                )
            ]
        )

        exit_code = run_pipeline(pipeline)
        assert exit_code == 1

    def test_run_multi_stage_pipeline(self):
        """测试运行多阶段流水线"""
        pipeline = Pipeline(
            name="Multi Stage",
            stages=[
                Stage(
                    name="stage1",
                    steps=[Step(name="s1", cmd="echo Stage1")]
                ),
                Stage(
                    name="stage2",
                    steps=[Step(name="s2", cmd="echo Stage2")]
                ),
            ]
        )

        exit_code = run_pipeline(pipeline)
        assert exit_code == 0


class TestPipelineResult:
    """测试流水线结果"""

    def test_pipeline_result_success(self):
        """测试成功结果"""
        result = PipelineResult("Test")
        assert result.success is True

        # 添加成功的阶段
        result.add_stage_result("build", [
            MagicMock(success=True),
            MagicMock(success=True),
        ])

        assert result.success is True
        assert result.get_exit_code() == 0

    def test_pipeline_result_failure(self):
        """测试失败结果"""
        result = PipelineResult("Test")
        result.add_stage_result("build", [
            MagicMock(success=True),
            MagicMock(success=False),
        ])

        assert result.success is False
        assert result.get_exit_code() == 1
