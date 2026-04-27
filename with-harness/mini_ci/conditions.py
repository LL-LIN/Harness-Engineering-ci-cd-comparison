"""
Condition evaluation module for Mini CI/CD Pipeline Engine.

This module provides functions to evaluate step execution conditions
based on pipeline state (success/failure).
"""

from typing import Optional, Dict, Any


def evaluate_condition(if_condition: Optional[str], pipeline_state: Dict[str, Any]) -> bool:
    """
    Evaluate whether a step should run based on the condition.

    Args:
        if_condition: The condition string ("success()", "failure()", "always()").
                      If None, defaults to "success()".
        pipeline_state: Dict with pipeline execution state.
            Expected keys: 'success' (bool), 'status' (str: "success"/"failure").

    Returns:
        True if the step should execute, False otherwise.
    """
    if if_condition is None:
        if_condition = "success()"

    if if_condition == "success()":
        return pipeline_state.get("success", False)
    elif if_condition == "failure()":
        return not pipeline_state.get("success", False)
    elif if_condition == "always()":
        return True

    # Invalid condition - default to not executing
    return False


def get_condition_display(condition: Optional[str]) -> str:
    """
    Get a display string for the condition.

    Args:
        condition: The condition string or None.

    Returns:
        A human-readable string for the condition.
    """
    if condition is None:
        return "success() (default)"
    return condition
