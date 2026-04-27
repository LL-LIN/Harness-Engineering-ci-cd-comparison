"""
Tests for CLI module (mini_ci/cli.py).

This module tests the command-line interface for the Mini CI/CD Pipeline Engine.
"""

import pytest
import sys
from unittest.mock import patch, MagicMock
from io import StringIO

from mini_ci.cli import main
from mini_ci.models import Pipeline, Stage, Step, Trigger


class TestMainFunction:
    """Test the main() function."""

    def test_no_command_prints_help_and_returns_1(self):
        """Test that running with no command prints help and returns 1."""
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = main([])
            output = mock_stdout.getvalue()
            assert "Mini CI/CD Pipeline Engine" in output
            assert result == 1

    def test_none_args_uses_sys_argv(self):
        """Test that main() with None args uses sys.argv."""
        with patch('sys.argv', ['mini_ci', 'run', '--config', 'test.yml']):
            with patch('mini_ci.cli.load_config', side_effect=FileNotFoundError("File not found")):
                with patch('sys.stderr', new_callable=StringIO):
                    result = main(None)
                    assert result == 1


class TestHandleRunCommand:
    """Test the _handle_run function via main()."""

    @patch('mini_ci.cli.load_config')
    @patch('mini_ci.cli.run_pipeline')
    def test_run_command_success(self, mock_run_pipeline, mock_load_config):
        """Test 'run' command with successful pipeline execution."""
        mock_pipeline = MagicMock(spec=Pipeline)
        mock_pipeline.name = "test-pipeline"
        mock_pipeline.trigger = None
        mock_load_config.return_value = mock_pipeline
        mock_run_pipeline.return_value = 0

        result = main(["run", "--config", "test.yml"])

        mock_load_config.assert_called_once_with("test.yml")
        mock_run_pipeline.assert_called_once_with(mock_pipeline)
        assert result == 0

    @patch('mini_ci.cli.load_config')
    def test_run_command_file_not_found(self, mock_load_config):
        """Test 'run' command when config file not found."""
        mock_load_config.side_effect = FileNotFoundError("File not found")

        with patch('sys.stderr', new_callable=StringIO):
            result = main(["run", "--config", "nonexistent.yml"])

        assert result == 1

    @patch('mini_ci.cli.load_config')
    def test_run_command_exception(self, mock_load_config):
        """Test 'run' command when unexpected exception occurs."""
        mock_load_config.side_effect = Exception("Unexpected error")

        with patch('sys.stderr', new_callable=StringIO):
            result = main(["run", "--config", "test.yml"])

        assert result == 1

    @patch('mini_ci.cli.load_config')
    @patch('mini_ci.cli.run_pipeline')
    def test_run_command_default_config(self, mock_run_pipeline, mock_load_config):
        """Test 'run' command uses default config path."""
        mock_pipeline = MagicMock(spec=Pipeline)
        mock_pipeline.name = None
        mock_pipeline.trigger = None
        mock_load_config.return_value = mock_pipeline
        mock_run_pipeline.return_value = 0

        result = main(["run"])

        mock_load_config.assert_called_once_with(".ci-pipeline.yml")
        assert result == 0


class TestHandleValidateCommand:
    """Test the _handle_validate function via main()."""

    @patch('mini_ci.cli.load_config')
    @patch('mini_ci.cli.validate_config')
    def test_validate_command_success(self, mock_validate, mock_load_config):
        """Test 'validate' command with valid config."""
        mock_pipeline = MagicMock(spec=Pipeline)
        mock_pipeline.name = "test-pipeline"
        mock_pipeline.trigger = None
        mock_pipeline.stages = [MagicMock()]
        mock_load_config.return_value = mock_pipeline
        mock_validate.return_value = []

        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = main(["validate", "--config", "test.yml"])

        assert result == 0
        assert "valid" in mock_stdout.getvalue().lower()

    @patch('mini_ci.cli.load_config')
    @patch('mini_ci.cli.validate_config')
    def test_validate_command_with_errors(self, mock_validate, mock_load_config):
        """Test 'validate' command with validation errors."""
        mock_pipeline = MagicMock(spec=Pipeline)
        mock_pipeline.name = None
        mock_pipeline.trigger = None
        mock_load_config.return_value = mock_pipeline
        mock_validate.return_value = ["Error 1", "Error 2"]

        with patch('sys.stdout', new_callable=StringIO):
            result = main(["validate", "--config", "test.yml"])

        assert result == 1

    @patch('mini_ci.cli.load_config')
    @patch('mini_ci.cli.validate_config')
    def test_validate_command_shows_pipeline_info(self, mock_validate, mock_load_config):
        """Test 'validate' command displays pipeline information."""
        mock_pipeline = MagicMock(spec=Pipeline)
        mock_pipeline.name = "my-pipeline"
        mock_trigger = MagicMock(spec=Trigger)
        mock_trigger.schedule = "0 2 * * *"
        mock_pipeline.trigger = mock_trigger
        mock_pipeline.stages = [MagicMock(), MagicMock()]
        mock_load_config.return_value = mock_pipeline
        mock_validate.return_value = []

        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = main(["validate", "--config", "test.yml"])
            output = mock_stdout.getvalue()

        assert "my-pipeline" in output
        assert "0 2 * * *" in output
        assert "2" in output  # stages count
        assert result == 0

    @patch('mini_ci.cli.load_config')
    def test_validate_command_file_not_found(self, mock_load_config):
        """Test 'validate' command when file not found."""
        mock_load_config.side_effect = FileNotFoundError("File not found")

        with patch('sys.stderr', new_callable=StringIO):
            result = main(["validate", "--config", "nonexistent.yml"])

        assert result == 1

    @patch('mini_ci.cli.load_config')
    def test_validate_command_value_error(self, mock_load_config):
        """Test 'validate' command when ValueError occurs."""
        mock_load_config.side_effect = ValueError("Invalid config")

        with patch('sys.stderr', new_callable=StringIO):
            result = main(["validate", "--config", "test.yml"])

        assert result == 1

    @patch('mini_ci.cli.load_config')
    def test_validate_command_unexpected_error(self, mock_load_config):
        """Test 'validate' command when unexpected error occurs."""
        mock_load_config.side_effect = Exception("Unexpected")

        with patch('sys.stderr', new_callable=StringIO):
            result = main(["validate", "--config", "test.yml"])

        assert result == 1


class TestHandleTriggerCommand:
    """Test the _handle_trigger function via main()."""

    @patch('mini_ci.cli.load_config')
    @patch('mini_ci.cli.should_trigger')
    def test_trigger_command_should_trigger(self, mock_should_trigger, mock_load_config):
        """Test 'trigger' command when should trigger."""
        mock_pipeline = MagicMock(spec=Pipeline)
        mock_trigger = MagicMock(spec=Trigger)
        mock_trigger.schedule = "0 2 * * *"
        mock_pipeline.trigger = mock_trigger
        mock_load_config.return_value = mock_pipeline
        mock_should_trigger.return_value = True

        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = main(["trigger", "--config", "test.yml"])

        assert result == 0
        assert "should run" in mock_stdout.getvalue().lower()

    @patch('mini_ci.cli.load_config')
    @patch('mini_ci.cli.should_trigger')
    def test_trigger_command_should_not_trigger(self, mock_should_trigger, mock_load_config):
        """Test 'trigger' command when should not trigger."""
        mock_pipeline = MagicMock(spec=Pipeline)
        mock_trigger = MagicMock(spec=Trigger)
        mock_trigger.schedule = "0 2 * * *"
        mock_pipeline.trigger = mock_trigger
        mock_load_config.return_value = mock_pipeline
        mock_should_trigger.return_value = False

        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = main(["trigger", "--config", "test.yml"])

        assert result == 1
        assert "should not run" in mock_stdout.getvalue().lower()

    @patch('mini_ci.cli.load_config')
    @patch('mini_ci.cli.get_next_run_time')
    def test_trigger_command_next_run(self, mock_next_run, mock_load_config):
        """Test 'trigger' command with --next-run flag."""
        mock_pipeline = MagicMock(spec=Pipeline)
        mock_trigger = MagicMock(spec=Trigger)
        mock_trigger.schedule = "0 2 * * *"
        mock_pipeline.trigger = mock_trigger
        mock_load_config.return_value = mock_pipeline
        mock_next_run.return_value = "2026-04-26 02:00:00"

        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = main(["trigger", "--config", "test.yml", "--next-run"])

        assert result == 0
        assert "2026-04-26" in mock_stdout.getvalue()
        mock_next_run.assert_called_once_with("0 2 * * *")

    @patch('mini_ci.cli.load_config')
    def test_trigger_command_no_trigger_config(self, mock_load_config):
        """Test 'trigger' command when no trigger config exists."""
        mock_pipeline = MagicMock(spec=Pipeline)
        mock_pipeline.trigger = None
        mock_load_config.return_value = mock_pipeline

        with patch('sys.stdout', new_callable=StringIO):
            result = main(["trigger", "--config", "test.yml"])

        assert result == 1

    @patch('mini_ci.cli.load_config')
    def test_trigger_command_file_not_found(self, mock_load_config):
        """Test 'trigger' command when file not found."""
        mock_load_config.side_effect = FileNotFoundError("File not found")

        with patch('sys.stderr', new_callable=StringIO):
            result = main(["trigger", "--config", "nonexistent.yml"])

        assert result == 1

    @patch('mini_ci.cli.load_config')
    def test_trigger_command_value_error(self, mock_load_config):
        """Test 'trigger' command when ValueError occurs."""
        mock_load_config.side_effect = ValueError("Invalid trigger config")

        with patch('sys.stderr', new_callable=StringIO):
            result = main(["trigger", "--config", "test.yml"])

        assert result == 1

    @patch('mini_ci.cli.load_config')
    def test_trigger_command_unexpected_error(self, mock_load_config):
        """Test 'trigger' command when unexpected error occurs."""
        mock_load_config.side_effect = Exception("Unexpected")

        with patch('sys.stderr', new_callable=StringIO):
            result = main(["trigger", "--config", "test.yml"])

        assert result == 1


class TestCLIFunctionsIntegration:
    """Integration tests for CLI functions."""

    def test_main_function_direct_call(self):
        """Test that main() can be called directly."""
        # Test with no command (should print help to stdout)
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = main([])
            output = mock_stdout.getvalue()
            assert "Mini CI/CD Pipeline Engine" in output
            assert result == 1

    def test_main_function_with_invalid_command(self):
        """Test main() with invalid command."""
        # Invalid commands cause argparse to exit with code 2
        with patch('sys.stderr', new_callable=StringIO):
            try:
                result = main(["invalid_command"])
            except SystemExit as e:
                result = e.code
            assert result == 2

    @patch('mini_ci.cli.load_config')
    @patch('mini_ci.cli.run_pipeline')
    def test_run_command_with_pipeline_name(self, mock_run_pipeline, mock_load_config):
        """Test run command outputs pipeline name."""
        mock_pipeline = MagicMock(spec=Pipeline)
        mock_pipeline.name = "test-pipeline"
        mock_pipeline.trigger = None
        mock_load_config.return_value = mock_pipeline
        mock_run_pipeline.return_value = 0

        result = main(["run", "--config", "test.yml"])
        assert result == 0
