"""测试配置解析模块"""

import os
import tempfile
import yaml
import pytest

from ci_engine.config import load_pipeline, validate_config, load_include_pipelines
from ci_engine.models import Pipeline, Stage, Step


def _create_temp_yaml(config: dict) -> str:
    """创建临时 YAML 文件"""
    import tempfile
    fd, path = tempfile.mkstemp(suffix='.yml')
    try:
        with os.fdopen(fd, 'w') as f:
            yaml.dump(config, f)
        return path
    finally:
        pass


class TestValidateConfig:
    """测试配置验证"""

    def test_valid_config(self):
        """测试有效配置"""
        config = {
            "pipeline": {
                "name": "Test",
                "stages": [
                    {
                        "name": "build",
                        "steps": [
                            {"name": "test", "cmd": "echo hi"}
                        ]
                    }
                ]
            }
        }
        is_valid, msg = validate_config(config)
        assert is_valid is True
        assert msg == ""

    def test_missing_pipeline(self):
        """测试缺少 pipeline"""
        config = {}
        is_valid, msg = validate_config(config)
        assert is_valid is False
        assert "pipeline" in msg

    def test_missing_stages(self):
        """测试缺少 stages"""
        config = {"pipeline": {"name": "Test"}}
        is_valid, msg = validate_config(config)
        assert is_valid is False
        assert "stages" in msg

    def test_empty_stages(self):
        """测试空 stages"""
        config = {"pipeline": {"name": "Test", "stages": []}}
        is_valid, msg = validate_config(config)
        assert is_valid is False
        assert "不能为空" in msg

    def test_missing_step_name(self):
        """测试缺少步骤名称"""
        config = {
            "pipeline": {
                "name": "Test",
                "stages": [
                    {
                        "name": "build",
                        "steps": [{"cmd": "echo hi"}]
                    }
                ]
            }
        }
        is_valid, msg = validate_config(config)
        assert is_valid is False
        assert "name" in msg

    def test_missing_step_cmd(self):
        """测试缺少步骤命令"""
        config = {
            "pipeline": {
                "name": "Test",
                "stages": [
                    {
                        "name": "build",
                        "steps": [{"name": "test"}]
                    }
                ]
            }
        }
        is_valid, msg = validate_config(config)
        assert is_valid is False
        assert "cmd" in msg


class TestLoadPipeline:
    """测试加载流水线"""

    def test_load_from_yaml(self):
        """测试从 YAML 加载"""
        config = {
            "pipeline": {
                "name": "My Pipeline",
                "stages": [
                    {
                        "name": "build",
                        "parallel": True,
                        "steps": [
                            {
                                "name": "install",
                                "cmd": "pip install",
                                "timeout": 300,
                                "if": "success()",
                                "artifacts": {"paths": ["dist/*"], "output": "out"}
                            }
                        ]
                    }
                ]
            }
        }

        path = _create_temp_yaml(config)
        try:
            pipeline = load_pipeline(path)
            assert isinstance(pipeline, Pipeline)
            assert pipeline.name == "My Pipeline"
            assert len(pipeline.stages) == 1
            assert pipeline.stages[0].name == "build"
            assert pipeline.stages[0].parallel is True
            assert len(pipeline.stages[0].steps) == 1
            assert pipeline.stages[0].steps[0].name == "install"
            assert pipeline.stages[0].steps[0].timeout == 300
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        with pytest.raises(FileNotFoundError):
            load_pipeline("nonexistent.yml")
