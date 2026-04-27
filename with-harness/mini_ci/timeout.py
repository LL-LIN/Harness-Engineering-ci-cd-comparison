"""
Timeout control module for Mini CI/CD Pipeline Engine.

This module provides functions to parse timeout strings and handle
step execution timeouts.
"""

import re
from typing import Optional, Union


def parse_timeout(timeout_input: Optional[Union[str, int, float]]) -> Optional[int]:
    """
    Parse timeout input and return timeout in seconds.

    Supported formats:
    - 300 (int/float) -> 300 seconds
    - "300" or "300s" -> 300 seconds
    - "5m" -> 5 minutes = 300 seconds
    - "1h" -> 1 hour = 3600 seconds

    Args:
        timeout_input: Timeout value as string or number.

    Returns:
        Timeout in seconds as integer, or None if timeout_input is None.

    Raises:
        ValueError: If timeout format is invalid or value is not positive.
    """
    if timeout_input is None:
        return None

    # If already a number
    if isinstance(timeout_input, (int, float)):
        if timeout_input <= 0:
            raise ValueError(f"Timeout must be positive, got {timeout_input}")
        return int(timeout_input)

    # Convert to string and parse
    timeout_str = str(timeout_input).strip()
    match = re.match(r'^(\d+)(s|m|h)?$', timeout_str)
    if not match:
        raise ValueError(
            f"Invalid timeout format: '{timeout_str}'. "
            f"Use formats like 300, '300s', '5m', '1h'"
        )

    value = int(match.group(1))
    unit = match.group(2) or 's'

    if value <= 0:
        raise ValueError(f"Timeout must be positive, got {value}")

    if unit == 's':
        return value
    elif unit == 'm':
        return value * 60
    elif unit == 'h':
        return value * 3600

    return value


def format_timeout(seconds: Optional[int]) -> str:
    """
    Format timeout in seconds to a human-readable string.

    Args:
        seconds: Timeout in seconds, or None.

    Returns:
        Human-readable timeout string.
    """
    if seconds is None:
        return "No timeout"

    if seconds >= 3600:
        hours = seconds // 3600
        remaining = seconds % 3600
        if remaining == 0:
            return f"{hours}h"
        minutes = remaining // 60
        return f"{hours}h {minutes}m" if minutes > 0 else f"{hours}h"
    elif seconds >= 60:
        minutes = seconds // 60
        remaining = seconds % 60
        if remaining == 0:
            return f"{minutes}m"
        return f"{minutes}m {remaining}s"
    else:
        return f"{seconds}s"
