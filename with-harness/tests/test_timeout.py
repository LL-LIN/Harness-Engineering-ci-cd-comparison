"""
Tests for the timeout module.

This module tests the timeout parsing and formatting functions.
"""

import pytest
from mini_ci.timeout import parse_timeout, format_timeout


class TestParseTimeout:
    """Test cases for parse_timeout function."""

    def test_none_returns_none(self):
        """Test that None returns None."""
        assert parse_timeout(None) is None

    def test_integer_returns_same(self):
        """Test that integer timeout returns same value."""
        assert parse_timeout(300) == 300
        assert parse_timeout(60) == 60

    def test_float_returns_int(self):
        """Test that float timeout returns integer."""
        assert parse_timeout(300.5) == 300
        assert parse_timeout(60.0) == 60

    def test_positive_number_string(self):
        """Test that number as string returns integer."""
        assert parse_timeout("300") == 300
        assert parse_timeout("60") == 60

    def test_seconds_format(self):
        """Test 's' suffix format."""
        assert parse_timeout("300s") == 300
        assert parse_timeout("60s") == 60

    def test_minutes_format(self):
        """Test 'm' suffix format (converts to seconds)."""
        assert parse_timeout("5m") == 300
        assert parse_timeout("1m") == 60
        assert parse_timeout("10m") == 600

    def test_hours_format(self):
        """Test 'h' suffix format (converts to seconds)."""
        assert parse_timeout("1h") == 3600
        assert parse_timeout("2h") == 7200

    def test_zero_raises_error(self):
        """Test that zero timeout raises ValueError."""
        with pytest.raises(ValueError, match="must be positive"):
            parse_timeout(0)

    def test_negative_raises_error(self):
        """Test that negative timeout raises ValueError."""
        with pytest.raises(ValueError, match="must be positive"):
            parse_timeout(-1)

    def test_invalid_format_raises_error(self):
        """Test that invalid format raises ValueError."""
        with pytest.raises(ValueError, match="Invalid timeout format"):
            parse_timeout("10x")

    def test_invalid_string_raises_error(self):
        """Test that invalid string raises ValueError."""
        with pytest.raises(ValueError, match="Invalid timeout format"):
            parse_timeout("abc")

    def test_empty_string_raises_error(self):
        """Test that empty string raises ValueError."""
        with pytest.raises(ValueError, match="Invalid timeout format"):
            parse_timeout("")


class TestFormatTimeout:
    """Test cases for format_timeout function."""

    def test_none_returns_no_timeout(self):
        """Test that None returns 'No timeout'."""
        assert format_timeout(None) == "No timeout"

    def test_seconds_format(self):
        """Test formatting seconds only."""
        assert format_timeout(30) == "30s"
        assert format_timeout(59) == "59s"

    def test_minutes_format(self):
        """Test formatting minutes."""
        assert format_timeout(60) == "1m"
        assert format_timeout(300) == "5m"
        assert format_timeout(3599) == "59m 59s"

    def test_hours_format(self):
        """Test formatting hours."""
        assert format_timeout(3600) == "1h"
        assert format_timeout(7200) == "2h"
        assert format_timeout(3660) == "1h 1m"

    def test_hours_with_minutes(self):
        """Test formatting hours with remaining minutes."""
        assert format_timeout(3900) == "1h 5m"
