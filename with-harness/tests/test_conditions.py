"""
Tests for the conditions module.

This module tests the condition evaluation logic for step execution.
"""

import pytest
from mini_ci.conditions import evaluate_condition, get_condition_display


class TestEvaluateCondition:
    """Test cases for evaluate_condition function."""

    def test_none_condition_defaults_to_success(self):
        """Test that None condition defaults to success()."""
        state = {"success": True, "status": "success"}
        assert evaluate_condition(None, state) is True

    def test_success_condition_with_success_state(self):
        """Test success() condition when pipeline succeeded."""
        state = {"success": True, "status": "success"}
        assert evaluate_condition("success()", state) is True

    def test_success_condition_with_failure_state(self):
        """Test success() condition when pipeline failed."""
        state = {"success": False, "status": "failure"}
        assert evaluate_condition("success()", state) is False

    def test_failure_condition_with_failure_state(self):
        """Test failure() condition when pipeline failed."""
        state = {"success": False, "status": "failure"}
        assert evaluate_condition("failure()", state) is True

    def test_failure_condition_with_success_state(self):
        """Test failure() condition when pipeline succeeded."""
        state = {"success": True, "status": "success"}
        assert evaluate_condition("failure()", state) is False

    def test_always_condition_with_success_state(self):
        """Test always() condition when pipeline succeeded."""
        state = {"success": True, "status": "success"}
        assert evaluate_condition("always()", state) is True

    def test_always_condition_with_failure_state(self):
        """Test always() condition when pipeline failed."""
        state = {"success": False, "status": "failure"}
        assert evaluate_condition("always()", state) is True

    def test_invalid_condition_returns_false(self):
        """Test that invalid condition returns False."""
        state = {"success": True, "status": "success"}
        # Invalid condition should return False
        assert evaluate_condition("invalid()", state) is False


class TestGetConditionDisplay:
    """Test cases for get_condition_display function."""

    def test_none_returns_default(self):
        """Test that None returns default display."""
        assert "success()" in get_condition_display(None)

    def test_valid_condition_returns_as_is(self):
        """Test that valid condition is returned as-is."""
        assert get_condition_display("failure()") == "failure()"
        assert get_condition_display("always()") == "always()"
