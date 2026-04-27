"""数据模型定义 - Pipeline, Stage, Step"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Step:
    """流水线步骤"""
    name: str
    cmd: str
    workdir: str = "."
    env: Optional[dict[str, str]] = None
    timeout: Optional[int] = None
    if_condition: str = "success()"
    artifacts: Optional[dict] = None
    parallel: bool = False

    def __post_init__(self):
        if self.env is None:
            self.env = {}
        if self.artifacts is None:
            self.artifacts = {}


@dataclass
class Stage:
    """流水线阶段"""
    name: str
    steps: list[Step]
    parallel: bool = False


@dataclass
class Pipeline:
    """流水线定义"""
    name: str
    stages: list[Stage]
    include: Optional[list[str]] = None
    trigger: Optional[dict] = None

    def __post_init__(self):
        if self.include is None:
            self.include = []
        if self.trigger is None:
            self.trigger = {}
