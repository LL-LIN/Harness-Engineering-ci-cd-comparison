"""
Data models for Mini CI/CD Pipeline Engine.

This module defines the core data structures used to represent a pipeline,
including Pipeline, Stage, Step, Artifacts, and Trigger dataclasses.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


@dataclass
class Artifacts:
    """
    Represents artifact collection configuration for a step.

    Attributes:
        paths: List of file/directory paths to collect (supports glob patterns).
    """

    paths: List[str]


@dataclass
class Step:
    """
    Represents a single step in a pipeline stage.

    Attributes:
        name: The name of the step (required).
        cmd: The shell command to execute (required).
        workdir: The working directory for command execution (default: ".").
        env: Environment variables specific to this step (default: {}).
        if_condition: Condition for step execution (default: None, treated as "success()").
            Valid values: "success()", "failure()", "always()".
        timeout: Timeout for step execution (default: None, no timeout).
            Can be a number (seconds) or string like "300s", "5m", "1h".
        artifacts: Artifact collection configuration (default: None).
        allow_failure: If True, step failure doesn't affect pipeline result (default: False).
        when: When to execute this step (default: "always").
            Valid values: "always", "manual".
        depends_on: List of step names that this step depends on (default: []).
            Dependencies must be within the same stage.
    """

    name: str
    cmd: str
    workdir: str = "."
    env: Dict[str, str] = field(default_factory=dict)
    if_condition: Optional[str] = None  # Default None, treated as "success()"
    timeout: Optional[str] = None       # String format, supports "300s", "5m", "1h" or number
    artifacts: Optional[Artifacts] = None  # Artifact collection config
    allow_failure: bool = False  # NEW - Sprint 3: step failure doesn't affect pipeline result
    when: str = "always"  # NEW - Sprint 3: "always" or "manual"
    depends_on: List[str] = field(default_factory=list)  # NEW - Sprint 3: step dependencies


@dataclass
class Stage:
    """
    Represents a stage in the pipeline, containing multiple steps.

    Attributes:
        name: The name of the stage (required).
        steps: List of Step objects to execute (required).
        parallel: Whether to execute steps in parallel (default: False).
        if_condition: Condition for stage execution (default: None).
    """

    name: str
    steps: List[Step]
    parallel: bool = False
    if_condition: Optional[str] = None


@dataclass
class Trigger:
    """
    Represents pipeline trigger configuration for scheduled execution.

    Attributes:
        schedule: Cron expression or special string for scheduled execution.
            Examples: "0 0 * * *" (daily at midnight), "@hourly", "@daily"
    """

    schedule: str


@dataclass
class Pipeline:
    """
    Represents the entire CI/CD pipeline configuration.

    Attributes:
        name: Optional name of the pipeline.
        stages: List of Stage objects to execute.
        trigger: Optional trigger configuration for scheduled execution.
        include: List of file paths to include as sub-pipelines.
    """

    name: Optional[str] = None
    stages: List[Stage] = field(default_factory=list)
    trigger: Optional[Trigger] = None  # NEW - Sprint 3: trigger configuration
    include: List[str] = field(default_factory=list)  # NEW - Sprint 3: include paths
