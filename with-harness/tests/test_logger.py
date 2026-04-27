"""
Unit tests for logger module (logger.py).

This module tests the logging functions to ensure correct output
format with timestamps and stage/step labels.
"""

import pytest
from datetime import datetime
import re
from mini_ci.logger import log, log_step_output


class TestLog:
    """Tests for the log function."""

    def test_log_output_format(self, capsys):
        """Test that log output has the correct format."""
        log("build", "compile", "Starting step...")

        captured = capsys.readouterr()
        output = captured.out

        # Check format: YYYY-MM-DD HH:MM:SS [stage_name/step_name] message
        pattern = r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \[build/compile\] Starting step\.\.\.$'
        assert re.match(pattern, output.strip()), f"Output format incorrect: {output}"

    def test_log_without_step_name(self, capsys):
        """Test log output without step name."""
        log("pipeline", None, "Starting pipeline")

        captured = capsys.readouterr()
        output = captured.out

        # Check format: YYYY-MM-DD HH:MM:SS [pipeline] message
        pattern = r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \[pipeline\] Starting pipeline$'
        assert re.match(pattern, output.strip()), f"Output format incorrect: {output}"

    def test_log_timestamp_is_current(self, capsys):
        """Test that timestamp is current time."""
        now = datetime.now()
        log("test", "step", "Current time test")

        captured = capsys.readouterr()
        output = captured.out

        # Extract timestamp from output
        timestamp_str = output[:19]  # First 19 chars should be YYYY-MM-DD HH:MM:SS
        try:
            log_time = datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S")
            # Check that the timestamp is within the last minute
            time_diff = abs((now - log_time).total_seconds())
            assert time_diff < 60, f"Timestamp is not current: {time_diff} seconds off"
        except ValueError as e:
            pytest.fail(f"Timestamp format incorrect: {e}")


class TestLogStepOutput:
    """Tests for the log_step_output function."""

    def test_log_step_output_format(self, capsys):
        """Test that step output has the correct format."""
        log_step_output("build", "compile", "Some output line")

        captured = capsys.readouterr()
        output = captured.out

        # Check format: YYYY-MM-DD HH:MM:SS [stage_name/step_name] line
        pattern = r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \[build/compile\] Some output line$'
        assert re.match(pattern, output.strip()), f"Output format incorrect: {output}"
