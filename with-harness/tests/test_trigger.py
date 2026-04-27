"""
Tests for trigger module (trigger.py).

This module tests the cron-based scheduled execution trigger functionality,
including cron expression parsing, special strings, and trigger evaluation.
"""

import pytest
from datetime import datetime, timedelta
from mini_ci.trigger import (
    expand_special_string,
    should_trigger,
    get_next_run_time,
    parse_trigger_config,
    SPECIAL_STRINGS
)


class TestExpandSpecialString:
    """Tests for the expand_special_string function."""

    def test_expand_daily(self):
        """Test @daily expansion."""
        assert expand_special_string("@daily") == "0 0 * * *"
        assert expand_special_string("@DAILY") == "0 0 * * *"

    def test_expand_midnight(self):
        """Test @midnight expansion."""
        assert expand_special_string("@midnight") == "0 0 * * *"

    def test_expand_hourly(self):
        """Test @hourly expansion."""
        assert expand_special_string("@hourly") == "0 * * * *"

    def test_expand_weekly(self):
        """Test @weekly expansion."""
        assert expand_special_string("@weekly") == "0 0 * * 0"

    def test_expand_monthly(self):
        """Test @monthly expansion."""
        assert expand_special_string("@monthly") == "0 0 1 * *"

    def test_expand_yearly(self):
        """Test @yearly expansion."""
        assert expand_special_string("@yearly") == "0 0 1 1 *"

    def test_expand_annually(self):
        """Test @annually expansion."""
        assert expand_special_string("@annually") == "0 0 1 1 *"

    def test_no_expansion_needed(self):
        """Test that standard cron expressions are returned as-is."""
        cron = "0 0 * * *"
        assert expand_special_string(cron) == cron

    def test_unknown_special_string(self):
        """Test that unknown strings are returned as-is."""
        assert expand_special_string("@unknown") == "@unknown"


class TestShouldTrigger:
    """Tests for the should_trigger function."""

    def test_reboot_always_triggers(self):
        """Test that @reboot always triggers."""
        assert should_trigger("@reboot") is True

    def test_should_trigger_past_minute(self):
        """Test trigger when current time is just past scheduled time."""
        from croniter import croniter

        # Create a cron that runs every hour at 0 minutes
        cron = "0 * * * *"

        # Use a fixed time: 2026-04-25 11:00:30 (30 seconds past the hour)
        test_now = datetime(2026, 4, 25, 11, 0, 30)

        # In should_trigger:
        # - check_time = test_now - 1 min = 10:59:30
        # - next_after_check = croniter(cron, check_time).get_next()
        #   This should return 11:00:00
        # - check_time (10:59:30) <= next_run (11:00:00) <= test_now (11:00:30)
        # - Returns True

        assert should_trigger(cron, now=test_now) is True

    def test_should_not_trigger_future(self, monkeypatch):
        """Test that trigger returns False when scheduled time is in future."""
        from croniter import croniter

        # Create a cron that runs daily at midnight
        cron = "0 0 * * *"

        # Mock datetime.now to return a time before the next run
        now = datetime.now()
        cron_obj = croniter(cron, now)
        next_run = cron_obj.get_next(datetime)

        # Set now to 1 hour before the scheduled time
        mock_now = next_run - timedelta(hours=1)

        class MockDateTime:
            @classmethod
            def now(cls):
                return mock_now

        monkeypatch.setattr("mini_ci.trigger.datetime", MockDateTime)

        assert should_trigger(cron) is False

    def test_invalid_cron_expression(self):
        """Test that invalid cron expression returns False."""
        assert should_trigger("invalid cron") is False


class TestGetNextRunTime:
    """Tests for the get_next_run_time function."""

    def test_next_run_daily(self):
        """Test getting next run time for daily cron."""
        now = datetime.now()
        next_run = get_next_run_time("0 0 * * *")

        # Next run should be in the future
        assert next_run > now

        # Should be at midnight
        assert next_run.hour == 0
        assert next_run.minute == 0

    def test_next_run_hourly(self):
        """Test getting next run time for hourly cron."""
        now = datetime.now()
        next_run = get_next_run_time("0 * * * *")

        # Next run should be in the future
        assert next_run > now

        # Should be at the top of the hour
        assert next_run.minute == 0

    def test_next_run_reboot_raises(self):
        """Test that @reboot raises ValueError for next run time."""
        with pytest.raises(ValueError, match="@reboot does not have a next run time"):
            get_next_run_time("@reboot")

    def test_next_run_special_string(self):
        """Test next run time with special string."""
        now = datetime.now()
        next_run = get_next_run_time("@daily")

        # Next run should be in the future
        assert next_run > now

        # Should be at midnight
        assert next_run.hour == 0
        assert next_run.minute == 0


class TestParseTriggerConfig:
    """Tests for the parse_trigger_config function."""

    def test_parse_valid_schedule(self):
        """Test parsing valid schedule config."""
        config = {"schedule": "0 0 * * *"}
        result = parse_trigger_config(config)

        assert result["schedule"] == "0 0 * * *"

    def test_parse_special_string(self):
        """Test parsing special string config."""
        config = {"schedule": "@daily"}
        result = parse_trigger_config(config)

        assert result["schedule"] == "@daily"

    def test_parse_missing_schedule(self):
        """Test that missing schedule raises ValueError."""
        config = {"not_schedule": "value"}

        with pytest.raises(ValueError, match="must contain 'schedule' field"):
            parse_trigger_config(config)

    def test_parse_non_dict(self):
        """Test that non-dict config raises ValueError."""
        with pytest.raises(ValueError, match="must be a dictionary"):
            parse_trigger_config("not a dict")

    def test_parse_invalid_schedule_type(self):
        """Test that non-string schedule raises ValueError."""
        config = {"schedule": 123}

        with pytest.raises(ValueError, match="'schedule' must be a string"):
            parse_trigger_config(config)

    def test_parse_invalid_cron(self):
        """Test that invalid cron expression raises ValueError."""
        config = {"schedule": "invalid cron expression"}

        with pytest.raises(ValueError, match="Invalid cron expression"):
            parse_trigger_config(config)

    def test_parse_reboot_valid(self):
        """Test that @reboot is valid for parse_trigger_config."""
        config = {"schedule": "@reboot"}
        result = parse_trigger_config(config)

        assert result["schedule"] == "@reboot"
