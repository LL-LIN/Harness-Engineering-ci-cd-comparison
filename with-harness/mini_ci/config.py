"""
Configuration loading and parsing for Mini CI/CD Pipeline Engine.

This module handles reading and parsing YAML configuration files into
the Pipeline data model. Includes enhanced validation for Sprint 2 and Sprint 3 features.
"""

import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional

from .models import Pipeline, Stage, Step, Artifacts, Trigger
from .timeout import parse_timeout as parse_timeout_value
from .include import merge_pipeline_config


def load_config(config_path: str) -> Pipeline:
    """
    Load and parse a YAML configuration file into a Pipeline object.

    Args:
        config_path: Path to the YAML configuration file.

    Returns:
        Pipeline object containing the parsed configuration.

    Raises:
        FileNotFoundError: If the configuration file does not exist.
        yaml.YAMLError: If the YAML file cannot be parsed.
        ValueError: If the configuration structure is invalid.
    """
    config_file = Path(config_path)

    if not config_file.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    config_dir = config_file.parent

    with open(config_file, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if not isinstance(config, dict):
        raise ValueError("Configuration must be a YAML dictionary")

    # Process include directives FIRST (before parsing stages)
    config = merge_pipeline_config(config, config_dir)

    pipeline_config = config.get("pipeline", {})

    if not isinstance(pipeline_config, dict):
        raise ValueError("'pipeline' must be a dictionary")

    # Get pipeline name
    pipeline_name = pipeline_config.get("name")

    # Parse trigger configuration (NEW - Sprint 3)
    trigger = None
    trigger_config = pipeline_config.get("trigger")
    if trigger_config:
        trigger = _parse_trigger(trigger_config)

    # Get include paths (NEW - Sprint 3)
    include_paths = pipeline_config.get("include", [])

    # Get stages configuration
    stages_config = pipeline_config.get("stages", [])

    if not isinstance(stages_config, list):
        raise ValueError("'stages' must be a list")

    # Parse stages
    stages = []
    for stage_config in stages_config:
        stage = _parse_stage(stage_config)
        stages.append(stage)

    return Pipeline(
        name=pipeline_name,
        stages=stages,
        trigger=trigger,
        include=include_paths
    )


def _parse_trigger(trigger_config: Dict[str, Any]) -> Trigger:
    """
    Parse and validate trigger configuration.

    Args:
        trigger_config: Dictionary containing trigger configuration.

    Returns:
        Trigger object.

    Raises:
        ValueError: If trigger configuration is invalid.
    """
    if not isinstance(trigger_config, dict):
        raise ValueError("'trigger' must be a dictionary")

    schedule = trigger_config.get("schedule")
    if not schedule or not isinstance(schedule, str):
        raise ValueError("'trigger.schedule' must be a string")

    # Validate cron expression by trying to parse it
    # (using croniter via trigger module)
    from .trigger import parse_trigger_config
    try:
        parse_trigger_config(trigger_config)
    except ValueError as e:
        raise ValueError(f"Invalid trigger configuration: {e}")

    return Trigger(schedule=schedule)


def _parse_stage(stage_config: Dict[str, Any]) -> Stage:
    """
    Parse a stage configuration dictionary into a Stage object.

    Args:
        stage_config: Dictionary containing stage configuration.

    Returns:
        Stage object.

    Raises:
        ValueError: If the stage configuration is invalid.
    """
    if not isinstance(stage_config, dict):
        raise ValueError("Each stage must be a dictionary")

    name = stage_config.get("name")
    if not name or not isinstance(name, str):
        raise ValueError("Stage must have a 'name' field (string)")

    parallel = stage_config.get("parallel", False)
    if not isinstance(parallel, bool):
        raise ValueError(f"Stage '{name}': 'parallel' must be a boolean")

    steps_config = stage_config.get("steps", [])
    if not isinstance(steps_config, list):
        raise ValueError(f"Stage '{name}': 'steps' must be a list")

    steps = []
    for step_config in steps_config:
        step = _parse_step(step_config, name)
        steps.append(step)

    return Stage(name=name, steps=steps, parallel=parallel)


def _parse_step(step_config: Dict[str, Any], stage_name: str) -> Step:
    """
    Parse a step configuration dictionary into a Step object.

    Args:
        step_config: Dictionary containing step configuration.
        stage_name: Name of the parent stage (for error messages).

    Returns:
        Step object.

    Raises:
        ValueError: If the step configuration is invalid.
    """
    if not isinstance(step_config, dict):
        raise ValueError(f"Stage '{stage_name}': Each step must be a dictionary")

    name = step_config.get("name")
    if not name or not isinstance(name, str):
        raise ValueError(f"Stage '{stage_name}': Step must have a 'name' field (string)")

    cmd = step_config.get("cmd")
    if not cmd or not isinstance(cmd, str):
        raise ValueError(f"Stage '{stage_name}', Step '{name}': Step must have a 'cmd' field (string)")

    workdir = step_config.get("workdir", ".")
    if not isinstance(workdir, str):
        raise ValueError(f"Stage '{stage_name}', Step '{name}': 'workdir' must be a string")

    env = step_config.get("env", {})
    if not isinstance(env, dict):
        raise ValueError(f"Stage '{stage_name}', Step '{name}': 'env' must be a dictionary")
    # Ensure all env values are strings
    env = {str(k): str(v) for k, v in env.items()}

    # Parse Sprint 2 fields
    if_condition = _parse_if_condition(step_config, stage_name, name)
    timeout = _parse_timeout(step_config, stage_name, name)
    artifacts = _parse_artifacts(step_config, stage_name, name)

    # Parse Sprint 3 NEW fields
    allow_failure = step_config.get("allow_failure", False)
    if not isinstance(allow_failure, bool):
        raise ValueError(
            f"Stage '{stage_name}', Step '{name}': "
            f"'allow_failure' must be a boolean"
        )

    when = step_config.get("when", "always")
    if not isinstance(when, str):
        raise ValueError(
            f"Stage '{stage_name}', Step '{name}': "
            f"'when' must be a string"
        )
    valid_when = ["always", "manual"]
    if when not in valid_when:
        raise ValueError(
            f"Stage '{stage_name}', Step '{name}': "
            f"Invalid 'when' value: '{when}'. "
            f"Must be one of: {', '.join(valid_when)}"
        )

    depends_on = step_config.get("depends_on", [])
    if depends_on and not isinstance(depends_on, list):
        raise ValueError(
            f"Stage '{stage_name}', Step '{name}': "
            f"'depends_on' must be a list of step names"
        )
    # Validate that all dependencies are strings
    if depends_on:
        for i, dep in enumerate(depends_on):
            if not isinstance(dep, str):
                raise ValueError(
                    f"Stage '{stage_name}', Step '{name}': "
                    f"'depends_on[{i}]' must be a string (step name)"
                )

    return Step(
        name=name,
        cmd=cmd,
        workdir=workdir,
        env=env,
        if_condition=if_condition,
        timeout=timeout,
        artifacts=artifacts,
        allow_failure=allow_failure,
        when=when,
        depends_on=depends_on
    )


def _parse_if_condition(step_config: Dict[str, Any], stage_name: str, step_name: str) -> Optional[str]:
    """
    Parse and validate the 'if' condition field.

    Args:
        step_config: Step configuration dictionary.
        stage_name: Name of the parent stage.
        step_name: Name of the step.

    Returns:
        Condition string or None.

    Raises:
        ValueError: If the condition value is invalid.
    """
    if 'if' not in step_config:
        return None

    if_condition = step_config['if']
    if not isinstance(if_condition, str):
        raise ValueError(
            f"Stage '{stage_name}', Step '{step_name}': "
            f"'if' must be a string"
        )

    valid_conditions = ["success()", "failure()", "always()"]
    if if_condition not in valid_conditions:
        raise ValueError(
            f"Stage '{stage_name}', Step '{step_name}': "
            f"Invalid 'if' value: '{if_condition}'. "
            f"Must be one of: {', '.join(valid_conditions)}"
        )

    return if_condition


def _parse_timeout(step_config: Dict[str, Any], stage_name: str, step_name: str) -> Optional[str]:
    """
    Parse and validate the 'timeout' field.

    Args:
        step_config: Step configuration dictionary.
        stage_name: Name of the parent stage.
        step_name: Name of the step.

    Returns:
        Timeout as string (preserving original format) or None.

    Raises:
        ValueError: If the timeout format is invalid.
    """
    if 'timeout' not in step_config:
        return None

    timeout = step_config['timeout']

    # Validate by trying to parse it
    try:
        parse_timeout_value(timeout)
    except ValueError as e:
        raise ValueError(
            f"Stage '{stage_name}', Step '{step_name}': "
            f"Invalid field 'timeout': {e}"
        )

    # Return as string for storage
    return str(timeout)


def _parse_artifacts(step_config: Dict[str, Any], stage_name: str, step_name: str) -> Optional[Artifacts]:
    """
    Parse and validate the 'artifacts' field.

    Args:
        step_config: Step configuration dictionary.
        stage_name: Name of the parent stage.
        step_name: Name of the step.

    Returns:
        Artifacts object or None.

    Raises:
        ValueError: If the artifacts configuration is invalid.
    """
    if 'artifacts' not in step_config:
        return None

    artifacts_config = step_config['artifacts']
    if not isinstance(artifacts_config, dict):
        raise ValueError(
            f"Stage '{stage_name}', Step '{step_name}': "
            f"'artifacts' must be a dictionary"
        )

    if 'paths' not in artifacts_config:
        raise ValueError(
            f"Stage '{stage_name}', Step '{step_name}': "
            f"'artifacts' must contain 'paths' field"
        )

    paths = artifacts_config['paths']
    if not isinstance(paths, list):
        raise ValueError(
            f"Stage '{stage_name}', Step '{step_name}': "
            f"'artifacts.paths' must be a list"
        )

    # Validate that all paths are strings
    for i, path in enumerate(paths):
        if not isinstance(path, str):
            raise ValueError(
                f"Stage '{stage_name}', Step '{step_name}': "
                f"'artifacts.paths[{i}]' must be a string"
            )

    return Artifacts(paths=paths)


def validate_config(pipeline: Pipeline) -> List[str]:
    """
    Validate a Pipeline object and return a list of validation errors.

    Args:
        pipeline: The Pipeline object to validate.

    Returns:
        List of error messages (empty if valid).
    """
    errors = []

    # Check that stages exist and is non-empty
    if not pipeline.stages:
        errors.append("Pipeline must have at least one stage")
        return errors

    # Check for duplicate stage names
    stage_names = [stage.name for stage in pipeline.stages]
    duplicate_stages = [name for name in stage_names if stage_names.count(name) > 1]
    if duplicate_stages:
        errors.append(f"Stage name '{duplicate_stages[0]}' is not unique")

    for stage in pipeline.stages:
        # Check stage name
        if not stage.name or not isinstance(stage.name, str):
            errors.append("Stage must have a valid 'name' field (string)")
            continue

        # Check parallel field type
        if not isinstance(stage.parallel, bool):
            errors.append(f"Stage '{stage.name}': 'parallel' must be a boolean")

        # Check steps exist and is non-empty
        if not stage.steps:
            errors.append(f"Stage '{stage.name}': 'steps' must be a non-empty list")
            continue

        if not isinstance(stage.steps, list):
            errors.append(f"Stage '{stage.name}': 'steps' must be a list")
            continue

        # Check for duplicate step names within stage
        step_names = [step.name for step in stage.steps]
        seen_names = set()
        for name in step_names:
            if name in seen_names:
                errors.append(f"Stage '{stage.name}', Step '{name}': Step name is not unique within stage")
                break
            seen_names.add(name)

        # Validate step dependencies (NEW - Sprint 3)
        # This must be done after checking for duplicate step names
        if not errors or not any("Step name is not unique" in e for e in errors):
            from .pipeline import validate_step_dependencies
            dep_errors = validate_step_dependencies(stage.steps, stage.name)
            errors.extend(dep_errors)

        for step in stage.steps:
            # Check step name
            if not step.name or not isinstance(step.name, str):
                errors.append(f"Stage '{stage.name}': Step must have a valid 'name' field (string)")

            # Check step cmd
            if not step.cmd or not isinstance(step.cmd, str):
                errors.append(f"Stage '{stage.name}', Step '{step.name}': Step must have a valid 'cmd' field (string)")

            # Check workdir type
            if not isinstance(step.workdir, str):
                errors.append(f"Stage '{stage.name}', Step '{step.name}': 'workdir' must be a string")

            # Check env type
            if not isinstance(step.env, dict):
                errors.append(f"Stage '{stage.name}', Step '{step.name}': 'env' must be a dictionary")

            # Check allow_failure type (NEW - Sprint 3)
            if not isinstance(step.allow_failure, bool):
                errors.append(
                    f"Stage '{stage.name}', Step '{step.name}': "
                    f"'allow_failure' must be a boolean"
                )

            # Check when field (NEW - Sprint 3)
            if step.when not in ("always", "manual"):
                errors.append(
                    f"Stage '{stage.name}', Step '{step.name}': "
                    f"Invalid 'when' value: '{step.when}'. "
                    f"Must be 'always' or 'manual'"
                )

            # Check depends_on type (NEW - Sprint 3)
            if step.depends_on and not isinstance(step.depends_on, list):
                errors.append(
                    f"Stage '{stage.name}', Step '{step.name}': "
                    f"'depends_on' must be a list of step names"
                )

            # Validate if_condition if present
            if step.if_condition is not None:
                valid_conditions = ["success()", "failure()", "always()"]
                if step.if_condition not in valid_conditions:
                    errors.append(
                        f"Stage '{stage.name}', Step '{step.name}': "
                        f"Invalid 'if' value: '{step.if_condition}'. "
                        f"Must be one of: {', '.join(valid_conditions)}"
                    )

            # Validate timeout if present
            if step.timeout is not None:
                try:
                    parse_timeout_value(step.timeout)
                except ValueError as e:
                    errors.append(
                        f"Stage '{stage.name}', Step '{step.name}': "
                        f"Invalid field 'timeout': {e}"
                    )

            # Validate artifacts if present
            if step.artifacts is not None:
                if not isinstance(step.artifacts.paths, list):
                    errors.append(f"Stage '{stage.name}', Step '{step.name}': 'artifacts.paths' must be a list")
                else:
                    for i, path in enumerate(step.artifacts.paths):
                        if not isinstance(path, str):
                            errors.append(
                                f"Stage '{stage.name}', Step '{step.name}': "
                                f"'artifacts.paths[{i}]' must be a string"
                            )

    return errors
