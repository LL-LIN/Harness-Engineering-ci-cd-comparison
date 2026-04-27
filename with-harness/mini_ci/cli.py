"""
Command Line Interface for Mini CI/CD Pipeline Engine.

This module provides the CLI entry point for running the pipeline
using argparse to parse command-line arguments.
Includes Sprint 3 features: trigger command for cron-based execution.
"""

import argparse
import sys
from typing import Optional

from .config import load_config, validate_config
from .pipeline import run_pipeline
from .trigger import should_trigger, get_next_run_time


def main(args: Optional[list] = None) -> int:
    """
    Main CLI entry point.

    Args:
        args: Command line arguments (defaults to sys.argv[1:]).

    Returns:
        Exit code.
    """
    parser = argparse.ArgumentParser(
        description="Mini CI/CD Pipeline Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Run command
    run_parser = subparsers.add_parser("run", help="Run the pipeline")
    run_parser.add_argument(
        "--config",
        default=".ci-pipeline.yml",
        help="Path to the pipeline configuration file (default: .ci-pipeline.yml)",
    )

    # Validate command
    validate_parser = subparsers.add_parser("validate", help="Validate the configuration file")
    validate_parser.add_argument(
        "--config",
        default=".ci-pipeline.yml",
        help="Path to the pipeline configuration file (default: .ci-pipeline.yml)",
    )

    # Trigger command (NEW - Sprint 3)
    trigger_parser = subparsers.add_parser("trigger", help="Check if pipeline should trigger based on cron schedule")
    trigger_parser.add_argument(
        "--config",
        default=".ci-pipeline.yml",
        help="Path to the pipeline configuration file (default: .ci-pipeline.yml)",
    )
    trigger_parser.add_argument(
        "--next-run",
        action="store_true",
        help="Show next scheduled run time instead of checking if should trigger",
    )

    parsed_args = parser.parse_args(args)

    if parsed_args.command == "run":
        return _handle_run(parsed_args)
    elif parsed_args.command == "validate":
        return _handle_validate(parsed_args)
    elif parsed_args.command == "trigger":
        return _handle_trigger(parsed_args)
    else:
        parser.print_help()
        return 1


def _handle_run(args: argparse.Namespace) -> int:
    """
    Handle the 'run' command.

    Args:
        args: Parsed arguments containing the config path.

    Returns:
        Exit code.
    """
    try:
        pipeline = load_config(args.config)
        return run_pipeline(pipeline)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Error loading configuration: {e}", file=sys.stderr)
        return 1


def _handle_validate(args: argparse.Namespace) -> int:
    """
    Handle the 'validate' command with detailed error reporting.

    Args:
        args: Parsed arguments containing the config path.

    Returns:
        Exit code: 0 if valid, 1 if invalid.
    """
    try:
        pipeline = load_config(args.config)

        # Run additional validation
        errors = validate_config(pipeline)

        if errors:
            print(f"Validation failed with {len(errors)} error(s):")
            for error in errors:
                print(f"  - {error}")
            return 1

        print(f"Configuration file '{args.config}' is valid.")
        if pipeline.name:
            print(f"Pipeline name: {pipeline.name}")
        if pipeline.trigger:
            print(f"Trigger: {pipeline.trigger.schedule}")
        print(f"Stages: {len(pipeline.stages)}")
        return 0

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"Validation error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        return 1


def _handle_trigger(args: argparse.Namespace) -> int:
    """
    Handle the 'trigger' command.

    Args:
        args: Parsed arguments containing the config path.

    Returns:
        Exit code: 0 if should trigger, 1 otherwise.
    """
    try:
        pipeline = load_config(args.config)

        if not pipeline.trigger:
            print("No trigger configuration found.")
            return 1

        schedule = pipeline.trigger.schedule

        if args.next_run:
            # Show next run time
            next_run = get_next_run_time(schedule)
            print(f"Next scheduled run: {next_run}")
            return 0
        else:
            # Check if should trigger
            if should_trigger(schedule):
                print("Trigger condition met. Pipeline should run.")
                return 0
            else:
                print("Trigger condition not met. Pipeline should not run.")
                return 1

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"Trigger error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
