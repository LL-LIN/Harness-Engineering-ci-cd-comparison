"""
Logger module for Mini CI/CD Pipeline Engine.

This module provides logging functions for real-time output of pipeline
execution progress with timestamps and stage/step labels.
"""

from datetime import datetime
from typing import Optional


def log(stage_name: str, step_name: Optional[str] = None, message: str = "") -> None:
    """
    Output a log message with timestamp and stage/step label.

    Args:
        stage_name: Name of the stage.
        step_name: Name of the step (optional).
        message: The log message to output.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if step_name:
        label = f"[{stage_name}/{step_name}]"
    else:
        label = f"[{stage_name}]"

    print(f"{timestamp} {label} {message}")


def log_step_output(stage_name: str, step_name: str, line: str) -> None:
    """
    Output a line of step command output with timestamp and label.

    Args:
        stage_name: Name of the stage.
        step_name: Name of the step.
        line: A line of output from the command.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"{timestamp} [{stage_name}/{step_name}] {line.rstrip()}")
