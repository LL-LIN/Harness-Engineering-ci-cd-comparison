"""YAML 配置解析与验证"""

import os
import yaml
from typing import Optional, Tuple

from .models import Pipeline, Stage, Step


def load_pipeline(path: str) -> Pipeline:
    """
    加载 YAML 配置文件并解析为 Pipeline 对象

    Args:
        path: YAML 配置文件路径

    Returns:
        Pipeline: 流水线对象

    Raises:
        FileNotFoundError: 文件不存在
        yaml.YAMLError: YAML 解析错误
        ValueError: 配置验证失败
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"配置文件不存在: {path}")

    with open(path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if config is None:
        raise ValueError("配置文件为空")

    # 验证配置
    is_valid, error_msg = validate_config(config)
    if not is_valid:
        raise ValueError(f"配置验证失败: {error_msg}")

    return _parse_pipeline(config)


def _parse_pipeline(config: dict) -> Pipeline:
    """解析配置字典为 Pipeline 对象"""
    pipeline_config = config.get("pipeline", {})

    name = pipeline_config.get("name", "Unnamed Pipeline")

    # 解析阶段
    stages = []
    for stage_config in pipeline_config.get("stages", []):
        stage = _parse_stage(stage_config)
        stages.append(stage)

    # 解析 include
    include = pipeline_config.get("include", [])

    # 解析 trigger
    trigger = pipeline_config.get("trigger", {})

    return Pipeline(
        name=name,
        stages=stages,
        include=include,
        trigger=trigger,
    )


def _parse_stage(stage_config: dict) -> Stage:
    """解析阶段配置"""
    name = stage_config.get("name", "Unnamed Stage")
    parallel = stage_config.get("parallel", False)

    # 解析步骤
    steps = []
    for step_config in stage_config.get("steps", []):
        step = _parse_step(step_config)
        steps.append(step)

    return Stage(
        name=name,
        steps=steps,
        parallel=parallel,
    )


def _parse_step(step_config: dict) -> Step:
    """解析步骤配置"""
    return Step(
        name=step_config.get("name", "Unnamed Step"),
        cmd=step_config.get("cmd", ""),
        workdir=step_config.get("workdir", "."),
        env=step_config.get("env", {}),
        timeout=step_config.get("timeout"),
        if_condition=step_config.get("if", "success()"),
        artifacts=step_config.get("artifacts", {}),
        parallel=step_config.get("parallel", False),
    )


def validate_config(config: dict) -> Tuple[bool, str]:
    """
    验证配置结构

    Args:
        config: 配置字典

    Returns:
        Tuple[bool, str]: (是否有效, 错误信息)
    """
    if not isinstance(config, dict):
        return False, "配置必须是字典类型"

    pipeline_config = config.get("pipeline")
    if pipeline_config is None:
        return False, "缺少 'pipeline' 配置项"

    if not isinstance(pipeline_config, dict):
        return False, "'pipeline' 必须是字典类型"

    # 验证 stages
    stages = pipeline_config.get("stages")
    if stages is None:
        return False, "缺少 'stages' 配置项"

    if not isinstance(stages, list):
        return False, "'stages' 必须是列表类型"

    if len(stages) == 0:
        return False, "'stages' 不能为空"

    for i, stage_config in enumerate(stages):
        if not isinstance(stage_config, dict):
            return False, f"阶段 {i} 必须是字典类型"

        if "name" not in stage_config:
            return False, f"阶段 {i} 缺少 'name' 属性"

        if "steps" not in stage_config:
            return False, f"阶段 '{stage_config.get('name', i)}' 缺少 'steps' 属性"

        if not isinstance(stage_config["steps"], list):
            return False, f"阶段 '{stage_config['name']}' 的 'steps' 必须是列表类型"

        for j, step_config in enumerate(stage_config["steps"]):
            if not isinstance(step_config, dict):
                return False, f"阶段 '{stage_config['name']}' 的步骤 {j} 必须是字典类型"

            if "name" not in step_config:
                return False, f"阶段 '{stage_config['name']}' 的步骤 {j} 缺少 'name' 属性"

            if "cmd" not in step_config:
                return False, f"阶段 '{stage_config['name']}' 的步骤 '{step_config.get('name', j)}' 缺少 'cmd' 属性"

    # 验证 include（可选）
    include = pipeline_config.get("include")
    if include is not None and not isinstance(include, list):
        return False, "'include' 必须是列表类型"

    # 验证 trigger（可选）
    trigger = pipeline_config.get("trigger")
    if trigger is not None and not isinstance(trigger, dict):
        return False, "'trigger' 必须是字典类型"

    return True, ""


def load_include_pipelines(base_dir: str, include_list: list[str]) -> list[Pipeline]:
    """
    加载 include 指定的子流水线

    Args:
        base_dir: 基础目录
        include_list: include 文件路径列表

    Returns:
        list[Pipeline]: 子流水线列表
    """
    pipelines = []
    for include_path in include_list:
        full_path = os.path.join(base_dir, include_path)
        if os.path.exists(full_path):
            pipeline = load_pipeline(full_path)
            pipelines.append(pipeline)
    return pipelines
