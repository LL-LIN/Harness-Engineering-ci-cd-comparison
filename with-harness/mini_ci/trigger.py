"""
Trigger module for Mini CI/CD Pipeline Engine.

This module handles cron-based scheduled execution triggers.
Supports standard 5-field cron expressions and special strings like @daily, @hourly, etc.
Uses the croniter library for reliable cron parsing.
"""

from croniter import croniter
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

# Special string mappings to standard cron expressions
SPECIAL_STRINGS = {
    '@daily': '0 0 * * *',
    '@midnight': '0 0 * * *',
    '@hourly': '0 * * * *',
    '@weekly': '0 0 * * 0',
    '@monthly': '0 0 1 * *',
    '@yearly': '0 0 1 1 *',
    '@annually': '0 0 1 1 *',
    '@reboot': '@reboot',  # Special handling required
}


def expand_special_string(schedule: str) -> str:
    """
    Expand special cron strings to standard cron expressions.

    Args:
        schedule: Cron expression or special string (e.g., '@daily', '@hourly').

    Returns:
        Standard 5-field cron expression.
    """
    return SPECIAL_STRINGS.get(schedule.lower(), schedule)


def should_trigger(schedule: str, now=None) -> bool:
    """
    Check if the pipeline should trigger based on cron schedule.

    The function checks if the current time is within 1 minute after
    the scheduled trigger time, which handles cases where the check
    runs shortly after the scheduled time.

    Args:
        schedule: Cron expression or special string.
        now: Optional datetime for testing. Defaults to datetime.now().

    Returns:
        True if should trigger, False otherwise.
    """
    # Handle @reboot special case
    if schedule.lower() == '@reboot':
        logger.info("Trigger: @reboot - always trigger on startup")
        return True

    # Expand special strings
    cron_expr = expand_special_string(schedule)

    if now is None:
        now = datetime.now()

    try:
        # Get the next run time from now
        cron = croniter(cron_expr, now)
        next_run_timestamp = cron.get_next()
        next_run = datetime.fromtimestamp(next_run_timestamp)

        # Get the previous run time (should be before now)
        cron2 = croniter(cron_expr, now)
        # Use a time far in the past to get the previous run time
        past_time = now - timedelta(days=1)
        cron_past = croniter(cron_expr, past_time)
        prev_runs = []
        for _ in range(24 * 60):  # Check up to 24 hours of runs
            run_time = datetime.fromtimestamp(cron_past.get_next())
            if run_time > now:
                break
            if run_time <= now:
                prev_runs.append(run_time)

        if not prev_runs:
            return False

        last_run = max(prev_runs)

        # Check if we are within 1 minute after the last run
        delta = (now - last_run).total_seconds()
        should = 0 <= delta < 60

        if should:
            logger.info(f"Trigger: Cron schedule '{schedule}' matched current time")
        else:
            logger.debug(f"Trigger: Cron schedule '{schedule}' did not match")

        return should
    except Exception as e:
        logger.error(f"Failed to parse cron expression '{schedule}': {e}")
        return False


def get_next_run_time(schedule: str) -> datetime:
    """
    Get the next scheduled run time.

    Args:
        schedule: Cron expression or special string.

    Returns:
        Datetime of next scheduled run.

    Raises:
        ValueError: If cron expression is invalid or @reboot is used.
    """
    if schedule.lower() == '@reboot':
        raise ValueError("@reboot does not have a next run time")

    cron_expr = expand_special_string(schedule)
    now = datetime.now()
    cron = croniter(cron_expr, now)
    next_run = cron.get_next(datetime)

    logger.debug(f"Next run time for '{schedule}': {next_run}")
    return next_run


def parse_trigger_config(trigger_config: dict) -> dict:
    """
    Parse and validate trigger configuration.

    Args:
        trigger_config: Dictionary containing trigger configuration.
            Expected format: {"schedule": "0 0 * * *"} or {"schedule": "@daily"}

    Returns:
        Parsed trigger configuration dictionary.

    Raises:
        ValueError: If trigger configuration is invalid.
    """
    if not isinstance(trigger_config, dict):
        raise ValueError("Trigger configuration must be a dictionary")

    if 'schedule' not in trigger_config:
        raise ValueError("Trigger configuration must contain 'schedule' field")

    schedule = trigger_config['schedule']
    if not isinstance(schedule, str):
        raise ValueError("Trigger 'schedule' must be a string")

    # Validate cron expression by trying to parse it
    # (except for @reboot which doesn't have a next run time)
    if schedule.lower() != '@reboot':
        try:
            cron_expr = expand_special_string(schedule)
            croniter(cron_expr)
        except Exception as e:
            raise ValueError(f"Invalid cron expression '{schedule}': {e}")

    return {"schedule": schedule}
