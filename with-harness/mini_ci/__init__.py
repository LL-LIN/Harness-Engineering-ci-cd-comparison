"""
Mini CI/CD Pipeline Engine

A lightweight, local-run CI/CD pipeline engine that reads YAML configuration files,
parses and executes defined pipeline stages and steps, supports serial/parallel
execution modes, and provides real-time log output and execution summaries.
"""

__version__ = "0.2.0"
__author__ = "Mini CI Team"

from .models import Pipeline, Stage, Step, Artifacts
from .config import load_config, validate_config
from .pipeline import run_pipeline
from .logger import log
from .conditions import evaluate_condition
from .timeout import parse_timeout
from .artifacts import collect_artifacts, get_artifacts_base_dir

__all__ = [
    "Pipeline",
    "Stage",
    "Step",
    "Artifacts",
    "load_config",
    "validate_config",
    "run_pipeline",
    "log",
    "evaluate_condition",
    "parse_timeout",
    "collect_artifacts",
    "get_artifacts_base_dir",
]
