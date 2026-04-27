"""
Pipeline execution engine for Mini CI/CD Pipeline Engine.

This module implements the core execution logic for running pipeline stages
and steps, supporting both sequential and parallel execution modes.
Includes Sprint 2 features: condition evaluation, timeout control, and artifacts collection.
Includes Sprint 3 features: allow_failure, when: manual, depends_on, and report generation.
"""

import os
import sys
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any, Set
from pathlib import Path
from datetime import datetime

from .models import Pipeline, Stage, Step
from .logger import log, log_step_output
from .conditions import evaluate_condition, get_condition_display
from .timeout import parse_timeout
from .artifacts import collect_artifacts
from .reporter import generate_report


def validate_step_dependencies(steps: List[Step], stage_name: str) -> List[str]:
    """
    Validate step dependencies within a stage.

    Checks:
    - All referenced steps exist in the same stage
    - No circular dependencies

    Args:
        steps: List of Step objects in the stage.
        stage_name: Name of the stage (for error messages).

    Returns:
        List of validation error messages (empty if valid).
    """
    errors = []
    step_names = {step.name for step in steps}

    # Check all dependencies exist
    for step in steps:
        if step.depends_on:
            for dep in step.depends_on:
                if dep not in step_names:
                    errors.append(
                        f"[Stage \'{stage_name}\', Step \'{step.name}\'] "
                        f"Depends on unknown step: \'{dep}\'"
                    )

    # Check for circular dependencies using DFS
    if not errors:
        graph = {step.name: set(step.depends_on or []) for step in steps}
        visited = set()
        rec_stack = set()

        def has_cycle(name):
            visited.add(name)
            rec_stack.add(name)
            for dep in graph.get(name, []):
                if dep not in visited:
                    if has_cycle(dep):
                        return True
                elif dep in rec_stack:
                    return True
            rec_stack.remove(name)
            return False

        for step in steps:
            if step.name not in visited:
                if has_cycle(step.name):
                    errors.append(
                        f"[Stage \'{stage_name}\'] Circular dependency detected"
                    )
                    break

    return errors


def resolve_step_order(steps: List[Step]) -> List[Step]:
    """
    Resolve step execution order using topological sort (Kahn\'s algorithm).

    Args:
        steps: List of Step objects.

    Returns:
        Steps in execution order (dependencies first).

    Raises:
        ValueError: If circular dependency detected.
    """
    # Build adjacency list and in-degree count
    step_map = {step.name: step for step in steps}
    in_degree = {step.name: 0 for step in steps}
    dependents = {step.name: [] for step in steps}

    for step in steps:
        if step.depends_on:
            for dep in step.depends_on:
                if dep in step_map:
                    dependents[dep].append(step.name)
                    in_degree[step.name] += 1

    # Topological sort (Kahn\'s algorithm)
    queue = [name for name, deg in in_degree.items() if deg == 0]
    result = []

    while queue:
        current = queue.pop(0)
        result.append(step_map[current])

        for dependent in dependents[current]:
            in_degree[dependent] -= 1
            if in_degree[dependent] == 0:
                queue.append(dependent)

    if len(result) != len(steps):
        raise ValueError("Circular dependency detected among steps")

    return result


def should_execute_manual_step(step_name: str) -> str:
    """
    Determine whether to execute a manual step.

    Returns:
        "execute" - Execute the step
        "skip" - Skip the step
        "prompt" - Prompt user for confirmation
    """
    # Check environment variables
    if os.environ.get('MINI_CI_SKIP_MANUAL', '').lower() == 'true':
        return "skip"
    if os.environ.get('MINI_CI_CONFIRM_MANUAL', '').lower() == 'true':
        return "execute"

    # Check if interactive
    if not sys.stdin.isatty():
        # Non-interactive environment, skip with warning
        return "skip"

    return "prompt"


def prompt_manual_step(step_name: str, stage_name: str) -> bool:
    """
    Prompt user for manual step confirmation.

    Args:
        step_name: Name of the step.
        stage_name: Name of the stage.

    Returns:
        True if user confirms, False if user skips.
    """
    log(stage_name, step_name,
        f"Manual step \'{step_name}\' requires confirmation.")

    while True:
        try:
            response = input(
                f"  Press Enter to continue, or type \'skip\' to skip: "
            ).strip().lower()
            if response == 'skip':
                return False
            elif response == '':
                return True
            else:
                print("  Invalid input. Press Enter or type \'skip\'.")
        except (EOFError, KeyboardInterrupt):
            return False


def run_pipeline(pipeline: Pipeline) -> int:
    """
    Execute a pipeline and return the exit code.

    Args:
        pipeline: The Pipeline object to execute.

    Returns:
        Exit code: 0 if all required steps succeeded, non-zero otherwise.
    """
    pipeline_start = datetime.now()

    if pipeline.name:
        log("pipeline", None, f"Starting pipeline: {pipeline.name}")
    else:
        log("pipeline", None, "Starting pipeline")

    log("pipeline", None, f"Total stages: {len(pipeline.stages)}")

    all_results = []
    stage_results = []

    # Pipeline state for condition evaluation
    # Tracks overall pipeline success/failure
    pipeline_state = {
        "success": True,  # Initially assume success (no steps executed yet)
        "status": "success"
    }

    for stage in pipeline.stages:
        stage_start = datetime.now()
        log("pipeline", None, f"Executing stage: {stage.name}")

        if stage.parallel:
            results = execute_stage_parallel(stage, pipeline_state)
        else:
            results = execute_stage_sequential(stage, pipeline_state)

        stage_end = datetime.now()
        all_results.extend(results)

        # Store stage result for report
        stage_results.append({
            "name": stage.name,
            "start_time": stage_start,
            "end_time": stage_end,
            "status": "success" if all(
                r.get("success", False) or r.get("skipped", False)
                for r in results
            ) else "failed",
            "steps": results
        })

        # Update pipeline state based on this stage\'s results
        # For condition evaluation: pipeline fails if any non-allow_failure step fails
        stage_success = all(
            r.get("success", False) or r.get("skipped", False) or
            (r.get("allow_failure", False) and not r.get("success", True))
            for r in results
        )
        pipeline_state["success"] = stage_success
        pipeline_state["status"] = "success" if stage_success else "failure"

    pipeline_end = datetime.now()

    # Calculate summary
    success_count = 0
    failure_count = 0
    allowed_failure_count = 0
    skipped_count = 0

    for result in all_results:
        if result.get("skipped", False):
            skipped_count += 1
        elif result.get("allow_failure", False) and result.get("returncode", 0) != 0:
            allowed_failure_count += 1
            success_count += 1  # Count as success for pipeline result
        elif result.get("success", False):
            success_count += 1
        else:
            failure_count += 1

    # Output summary
    log("pipeline", None, "\n" + "=" * 50)
    log("pipeline", None, "Execution Summary")
    log("pipeline", None, "=" * 50)

    for result in all_results:
        if result.get("skipped", False):
            status = "SKIPPED"
        elif result.get("success", False):
            if result.get("allow_failure", False) and result.get("returncode", 0) != 0:
                status = "FAILED (ALLOWED)"
            else:
                status = "SUCCESS"
        else:
            status = "FAILED"
        timed_out = " [TIMEOUT]" if result.get("timed_out", False) else ""
        log("pipeline", None, f"  [{result['stage']}/{result['name']}] {status}{timed_out} (exit code: {result['returncode']})")

    log("pipeline", None, "-" * 50)
    log("pipeline", None, f"Total: {len(all_results)} steps")
    log("pipeline", None, f"Success: {success_count}")
    log("pipeline", None, f"Failed (allowed): {allowed_failure_count}")
    log("pipeline", None, f"Failed: {failure_count}")
    log("pipeline", None, f"Skipped: {skipped_count}")
    log("pipeline", None, "=" * 50)

    # Generate report
    try:
        pipeline_result = {
            "name": pipeline.name,
            "start_time": pipeline_start,
            "end_time": pipeline_end,
            "status": "success" if failure_count == 0 else "failed",
            "stages": stage_results,
            "all_steps": all_results
        }
        report_path = generate_report(pipeline_result)
        log("pipeline", None, f"Report generated: {report_path}")
    except Exception as e:
        log("pipeline", None, f"Warning: Failed to generate report: {e}")

    # Return exit code based on failures (not counting allowed failures)
    return 0 if failure_count == 0 else 1


def execute_stage_sequential(stage: Stage, pipeline_state: dict) -> List[Dict[str, Any]]:
    """
    Execute all steps in a stage sequentially with condition evaluation.
    Respects depends_on by using topological sort.

    Args:
        stage: The Stage object to execute.
        pipeline_state: Current pipeline state for condition evaluation.

    Returns:
        List of result dictionaries for each step.
    """
    results = []
    step_results_map = {}  # Track results by step name for depends_on

    # Resolve step order based on dependencies
    try:
        ordered_steps = resolve_step_order(stage.steps)
    except ValueError as e:
        log("pipeline", stage.name, f"Error resolving step dependencies: {e}")
        # Return error results for all steps
        for step in stage.steps:
            results.append({
                "name": step.name,
                "stage": stage.name,
                "returncode": -1,
                "stdout": "",
                "stderr": str(e),
                "skipped": False,
                "success": False,
                "timed_out": False,
                "allow_failure": step.allow_failure,
                "start_time": datetime.now(),
                "end_time": datetime.now()
            })
        return results

    for step in ordered_steps:
        # Check if dependencies failed
        if step.depends_on:
            dep_failed = False
            for dep_name in step.depends_on:
                dep_result = step_results_map.get(dep_name)
                if dep_result and not dep_result.get("success", False):
                    dep_failed = True
                    break

            if dep_failed:
                log(stage.name, step.name, "Step skipped due to failed dependency")
                result = {
                    "name": step.name,
                    "stage": stage.name,
                    "returncode": 0,
                    "stdout": "",
                    "stderr": "",
                    "skipped": True,
                    "success": True,  # Skipped due to dependency
                    "timed_out": False,
                    "allow_failure": step.allow_failure,
                    "start_time": datetime.now(),
                    "end_time": datetime.now()
                }
                results.append(result)
                step_results_map[step.name] = result
                continue

        result = execute_step(step, stage.name, pipeline_state)
        results.append(result)
        step_results_map[step.name] = result

        # Update pipeline state for next step (based on this step\'s result)
        # For sequential execution, each step sees the result of the previous step
        step_success = result.get("success", False)
        pipeline_state["success"] = step_success
        pipeline_state["status"] = "success" if step_success else "failure"

    return results


def execute_stage_parallel(stage: Stage, pipeline_state: dict) -> List[Dict[str, Any]]:
    """
    Execute all steps in a stage.
    Note: depends_on is handled by executing in dependency order.

    Args:
        stage: The Stage object to execute.
        pipeline_state: Current pipeline state for condition evaluation.

    Returns:
        List of result dictionaries for each step.
    """
    results = []
    step_results_map = {}

    # For stages with dependencies, we still need to respect depends_on
    # Execute in topological order
    try:
        ordered_steps = resolve_step_order(stage.steps)
    except ValueError as e:
        log("pipeline", stage.name, f"Error resolving step dependencies: {e}")
        for step in stage.steps:
            results.append({
                "name": step.name,
                "stage": stage.name,
                "returncode": -1,
                "stdout": "",
                "stderr": str(e),
                "skipped": False,
                "success": False,
                "timed_out": False,
                "allow_failure": step.allow_failure,
                "start_time": datetime.now(),
                "end_time": datetime.now()
            })
        return results

    # Execute steps in dependency order
    for step in ordered_steps:
        # Check if dependencies failed
        if step.depends_on:
            dep_failed = False
            for dep_name in step.depends_on:
                dep_result = step_results_map.get(dep_name)
                if dep_result and not dep_result.get("success", False):
                    dep_failed = True
                    break

            if dep_failed:
                log(stage.name, step.name, "Step skipped due to failed dependency")
                result = {
                    "name": step.name,
                    "stage": stage.name,
                    "returncode": 0,
                    "stdout": "",
                    "stderr": "",
                    "skipped": True,
                    "success": True,
                    "timed_out": False,
                    "allow_failure": step.allow_failure,
                    "start_time": datetime.now(),
                    "end_time": datetime.now()
                }
                results.append(result)
                step_results_map[step.name] = result
                continue

        result = execute_step(step, stage.name, pipeline_state)
        results.append(result)
        step_results_map[step.name] = result

    return results


def execute_step(step: Step, stage_name: str, pipeline_state: dict) -> Dict[str, Any]:
    """
    Execute a single step with condition checking, timeout support,
    artifact collection, and Sprint 3 features (allow_failure, when: manual).

    Args:
        step: The Step object to execute.
        stage_name: Name of the parent stage.
        pipeline_state: Current pipeline state for condition evaluation.

    Returns:
        Dictionary containing execution result.
    """
    start_time = datetime.now()

    # Check condition first
    condition_display = get_condition_display(step.if_condition)
    if not evaluate_condition(step.if_condition, pipeline_state):
        log(stage_name, step.name, f"Step skipped due to condition: {condition_display}")
        return {
            "name": step.name,
            "stage": stage_name,
            "returncode": 0,
            "stdout": "",
            "stderr": "",
            "skipped": True,
            "success": True,  # Skipped steps don\'t affect success
            "timed_out": False,
            "allow_failure": step.allow_failure,
            "start_time": start_time,
            "end_time": datetime.now()
        }

    # Handle when: manual
    if step.when == "manual":
        manual_action = should_execute_manual_step(step.name)
        if manual_action == "skip":
            log(stage_name, step.name, f"Manual step \'{step.name}\' skipped (MINI_CI_SKIP_MANUAL=true or non-interactive)")
            return {
                "name": step.name,
                "stage": stage_name,
                "returncode": 0,
                "stdout": "",
                "stderr": "",
                "skipped": True,
                "success": True,
                "timed_out": False,
                "allow_failure": step.allow_failure,
                "start_time": start_time,
                "end_time": datetime.now()
            }
        elif manual_action == "prompt":
            if not prompt_manual_step(step.name, stage_name):
                log(stage_name, step.name, f"Manual step \'{step.name}\' skipped by user")
                return {
                    "name": step.name,
                    "stage": stage_name,
                    "returncode": 0,
                    "stdout": "",
                    "stderr": "",
                    "skipped": True,
                    "success": True,
                    "timed_out": False,
                    "allow_failure": step.allow_failure,
                    "start_time": start_time,
                    "end_time": datetime.now()
                }

    log(stage_name, step.name, f"Starting step: {step.name}")
    log(stage_name, step.name, f"Condition \'{condition_display}\' met, executing step")
    log(stage_name, step.name, f"Command: {step.cmd}")
    log(stage_name, step.name, f"Workdir: {step.workdir}")

    if step.when == "manual":
        log(stage_name, step.name, "Manual step confirmed, executing...")

    if step.env:
        log(stage_name, step.name, f"Environment variables: {list(step.env.keys())}")

    # Parse timeout if specified
    timeout_seconds = None
    if step.timeout:
        try:
            timeout_seconds = parse_timeout(step.timeout)
            log(stage_name, step.name, f"Timeout: {timeout_seconds}s")
        except ValueError as e:
            log(stage_name, step.name, f"Invalid timeout value: {e}")
            return {
                "name": step.name,
                "stage": stage_name,
                "returncode": -1,
                "stdout": "",
                "stderr": str(e),
                "skipped": False,
                "success": False,
                "timed_out": False,
                "allow_failure": step.allow_failure,
                "start_time": start_time,
                "end_time": datetime.now()
            }

    # Prepare environment variables
    env = dict(os.environ)
    if step.env:
        env.update(step.env)

    # Execute the command
    try:
        process = subprocess.Popen(
            step.cmd,
            shell=True,
            cwd=step.workdir,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1,
        )

        # Read output in real-time with optional timeout
        stdout_lines = []
        timed_out = False

        if timeout_seconds:
            # Use subprocess.run-like timeout handling
            try:
                import threading
                kill_event = threading.Event()

                def kill_process():
                    kill_event.set()
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()

                timer = threading.Timer(timeout_seconds, kill_process)
                timer.start()

                # Read output
                if process.stdout:
                    for line in process.stdout:
                        if kill_event.is_set():
                            break
                        log_step_output(stage_name, step.name, line)
                        stdout_lines.append(line)

                timer.cancel()
                process.wait()

                if kill_event.is_set():
                    timed_out = True
                    log(stage_name, step.name, f"Step timed out after {timeout_seconds} seconds")

            except Exception as e:
                if 'timer' in locals():
                    timer.cancel()
                raise
        else:
            # No timeout - read normally
            if process.stdout:
                for line in process.stdout:
                    log_step_output(stage_name, step.name, line)
                    stdout_lines.append(line)
            process.wait()

        returncode = process.returncode
        end_time = datetime.now()

        if timed_out:
            returncode = -1
            log(stage_name, step.name, "Step failed: timed out")
        elif returncode == 0:
            log(stage_name, step.name, "Step completed successfully")

            # Collect artifacts after successful step
            if step.artifacts:
                log(stage_name, step.name, "Collecting artifacts...")
                try:
                    workdir_path = Path(step.workdir).resolve()
                    collected = collect_artifacts(step, stage_name, workdir_path)
                    if collected:
                        log(stage_name, step.name, f"Artifacts collected: {len(collected)} item(s)")
                except Exception as e:
                    log(stage_name, step.name, f"Error collecting artifacts: {e}")
        else:
            log(stage_name, step.name, f"Step failed with exit code: {returncode}")
            if step.allow_failure:
                log(stage_name, step.name, "Step failed but allow_failure is set")

        success = (returncode == 0 and not timed_out) or (step.allow_failure and returncode != 0)

        return {
            "name": step.name,
            "stage": stage_name,
            "returncode": returncode,
            "stdout": "".join(stdout_lines),
            "stderr": "",
            "skipped": False,
            "success": success,
            "timed_out": timed_out,
            "allow_failure": step.allow_failure,
            "start_time": start_time,
            "end_time": end_time
        }

    except Exception as e:
        end_time = datetime.now()
        log(stage_name, step.name, f"Error executing step: {e}")
        return {
            "name": step.name,
            "stage": stage_name,
            "returncode": -1,
            "stdout": "",
            "stderr": str(e),
            "skipped": False,
            "success": False,
            "timed_out": False,
            "allow_failure": step.allow_failure,
            "start_time": start_time,
            "end_time": end_time
        }