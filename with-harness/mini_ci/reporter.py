"""
Reporter module for Mini CI/CD Pipeline Engine.

This module generates JSON format execution reports after pipeline completion.
Reports include pipeline info, stage/step results, and summary statistics.
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional


def get_report_dir() -> Path:
    """
    Get the directory for storing pipeline reports.

    The report directory can be customized via the MINI_CI_REPORT_DIR
    environment variable. Defaults to the current working directory.

    Returns:
        Path to report directory.
    """
    import os
    env_dir = os.environ.get("MINI_CI_REPORT_DIR")
    if env_dir:
        return Path(env_dir)
    return Path.cwd()


def _get_step_status(step_result: Dict[str, Any]) -> str:
    """
    Determine step status string for report.

    Args:
        step_result: Dictionary containing step execution result.

    Returns:
        Status string: "success", "failed", "failed_but_allowed", or "skipped".
    """
    if step_result.get("skipped"):
        return "skipped"
    if step_result.get("returncode") == 0:
        return "success"
    if step_result.get("allow_failure"):
        return "failed_but_allowed"
    return "failed"


def generate_report(pipeline_result: Dict[str, Any]) -> Path:
    """
    Generate pipeline execution report in JSON format.

    Args:
        pipeline_result: Dictionary containing pipeline execution results.
            Expected keys:
            - name: pipeline name (str, optional)
            - start_time: pipeline start time (datetime)
            - end_time: pipeline end time (datetime)
            - status: pipeline status (str)
            - stages: list of stage results, each containing:
                - name: stage name
                - start_time: stage start time (datetime)
                - end_time: stage end time (datetime)
                - status: stage status
                - steps: list of step results, each containing:
                    - name: step name
                    - start_time: step start time (datetime)
                    - end_time: step end time (datetime)
                    - returncode: step return code
                    - skipped: whether step was skipped
                    - allow_failure: whether step has allow_failure set

    Returns:
        Path to the generated report file.

    Raises:
        Exception: If report generation fails (logged but doesn't affect pipeline).
    """
    report = {
        "pipeline": {
            "name": pipeline_result.get("name") if pipeline_result.get("name") is not None else "unnamed",
            "start_time": pipeline_result["start_time"].isoformat(),
            "end_time": pipeline_result["end_time"].isoformat(),
            "duration_seconds": (
                pipeline_result["end_time"] - pipeline_result["start_time"]
            ).total_seconds(),
            "status": pipeline_result.get("status", "unknown")
        },
        "stages": [],
        "summary": {
            "total_steps": 0,
            "successful": 0,
            "failed": 0,
            "failed_but_allowed": 0,
            "skipped": 0,
            "total_duration_seconds": 0
        }
    }

    summary = report["summary"]

    for stage_result in pipeline_result.get("stages", []):
        stage_report = {
            "name": stage_result["name"],
            "status": stage_result.get("status", "unknown"),
            "start_time": stage_result["start_time"].isoformat(),
            "end_time": stage_result["end_time"].isoformat(),
            "duration_seconds": (
                stage_result["end_time"] - stage_result["start_time"]
            ).total_seconds(),
            "steps": []
        }

        for step_result in stage_result.get("steps", []):
            step_report = {
                "name": step_result["name"],
                "status": _get_step_status(step_result),
                "start_time": step_result["start_time"].isoformat(),
                "end_time": step_result["end_time"].isoformat(),
                "duration_seconds": (
                    step_result["end_time"] - step_result["start_time"]
                ).total_seconds(),
                "returncode": step_result.get("returncode", -1),
                "allow_failure": step_result.get("allow_failure", False)
            }
            stage_report["steps"].append(step_report)

            # Update summary
            summary["total_steps"] += 1
            summary["total_duration_seconds"] += step_report["duration_seconds"]
            status = step_report["status"]
            if status == "success":
                summary["successful"] += 1
            elif status == "failed_but_allowed":
                summary["failed_but_allowed"] += 1
            elif status == "skipped":
                summary["skipped"] += 1
            else:
                summary["failed"] += 1

        report["stages"].append(stage_report)

    # Write report to file
    report_path = get_report_dir() / "pipeline-report.json"
    try:
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to write report to {report_path}: {e}")
        raise

    return report_path
