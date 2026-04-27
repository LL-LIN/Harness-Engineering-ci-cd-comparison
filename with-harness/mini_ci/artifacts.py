"""
Artifacts collection module for Mini CI/CD Pipeline Engine.

This module provides functions to collect build artifacts after
successful step execution.
"""

import os
import shutil
import logging
from pathlib import Path
from typing import Optional, List

from .models import Step, Artifacts

logger = logging.getLogger(__name__)


def get_artifacts_base_dir() -> Path:
    """
    Get the base artifacts directory.

    Returns:
        Path to artifacts directory (from MINI_CI_ARTIFACTS_DIR env or default).
    """
    env_dir = os.environ.get("MINI_CI_ARTIFACTS_DIR")
    if env_dir:
        return Path(env_dir)
    return Path.cwd() / "artifacts"


def get_artifact_path(stage_name: str, step_name: str) -> Path:
    """
    Get the artifact storage path for a specific step.

    Args:
        stage_name: Name of the parent stage.
        step_name: Name of the step.

    Returns:
        Path in format: artifacts/{stage_name}/{step_name}/
    """
    return get_artifacts_base_dir() / stage_name / step_name


def collect_artifacts(step: Step, stage_name: str, workdir: Path) -> List[str]:
    """
    Collect artifacts after a successful step execution.

    Args:
        step: The Step object with artifact configuration.
        stage_name: Name of the parent stage.
        workdir: The working directory for resolving relative paths.

    Returns:
        List of collected artifact paths (relative to artifact dir).

    Note:
        Artifact collection failures do not affect step execution result.
        Errors are logged but don't raise exceptions.
    """
    if step.artifacts is None:
        return []

    collected = []
    artifact_dir = get_artifact_path(stage_name, step.name)
    artifact_dir.mkdir(parents=True, exist_ok=True)

    for path_pattern in step.artifacts.paths:
        try:
            # Resolve glob patterns
            matched_paths = list(workdir.glob(path_pattern))

            if not matched_paths:
                logger.warning(f"Artifact pattern '{path_pattern}' did not match any files in {workdir}")
                continue

            for src in matched_paths:
                if not src.exists():
                    logger.warning(f"Artifact path does not exist: {src}")
                    continue

                try:
                    if src.is_dir():
                        dest = artifact_dir / src.name
                        if dest.exists():
                            shutil.rmtree(dest)
                        shutil.copytree(src, dest)
                        logger.info(f"Artifact collected: {src} -> {dest}")
                        collected.append(str(dest.relative_to(artifact_dir)))
                    else:
                        dest = artifact_dir / src.name
                        if dest.exists():
                            dest.unlink()
                        shutil.copy2(src, dest)
                        logger.info(f"Artifact collected: {src} -> {dest}")
                        collected.append(str(dest.relative_to(artifact_dir)))
                except (PermissionError, OSError) as e:
                    logger.error(f"Failed to collect artifact {src}: {e}")
                    # Continue collecting other artifacts, don't fail the step
        except Exception as e:
            logger.error(f"Error processing artifact pattern '{path_pattern}': {e}")

    return collected
