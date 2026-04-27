"""
Tests for reporter module (reporter.py).

This module tests the JSON report generation functionality,
including report structure, step status determination, and summary statistics.
"""

import pytest
import json
from pathlib import Path
from datetime import datetime, timedelta
from mini_ci.reporter import generate_report, get_report_dir, _get_step_status


class TestGetStepStatus:
    """Tests for the _get_step_status helper function."""

    def test_success_status(self):
        """Test status for successful step."""
        step_result = {"returncode": 0, "skipped": False, "allow_failure": False}
        assert _get_step_status(step_result) == "success"

    def test_failed_status(self):
        """Test status for failed step without allow_failure."""
        step_result = {"returncode": 1, "skipped": False, "allow_failure": False}
        assert _get_step_status(step_result) == "failed"

    def test_failed_but_allowed_status(self):
        """Test status for failed step with allow_failure."""
        step_result = {"returncode": 1, "skipped": False, "allow_failure": True}
        assert _get_step_status(step_result) == "failed_but_allowed"

    def test_skipped_status(self):
        """Test status for skipped step."""
        step_result = {"returncode": 0, "skipped": True, "allow_failure": False}
        assert _get_step_status(step_result) == "skipped"

    def test_failed_with_allow_failure_true(self):
        """Test status for step with allow_failure=True and non-zero returncode."""
        step_result = {"returncode": 1, "skipped": False, "allow_failure": True}
        assert _get_step_status(step_result) == "failed_but_allowed"

    def test_success_with_allow_failure(self):
        """Test status for successful step with allow_failure=True."""
        step_result = {"returncode": 0, "skipped": False, "allow_failure": True}
        assert _get_step_status(step_result) == "success"


class TestGetReportDir:
    """Tests for the get_report_dir function."""

    def test_default_report_dir(self, monkeypatch):
        """Test default report directory (current working directory)."""
        monkeypatch.delenv("MINI_CI_REPORT_DIR", raising=False)
        assert get_report_dir() == Path.cwd()

    def test_custom_report_dir_from_env(self, monkeypatch, tmp_path):
        """Test custom report directory from environment variable."""
        monkeypatch.setenv("MINI_CI_REPORT_DIR", str(tmp_path))
        assert get_report_dir() == tmp_path

    def test_custom_report_dir_nonexistent(self, monkeypatch, tmp_path):
        """Test that custom report dir can be a non-existent path."""
        new_dir = tmp_path / "new_dir"
        monkeypatch.setenv("MINI_CI_REPORT_DIR", str(new_dir))
        # Should return the path even if it doesn't exist yet
        assert get_report_dir() == new_dir


class TestGenerateReport:
    """Tests for the generate_report function."""

    def test_generate_simple_report(self, tmp_path, monkeypatch):
        """Test generating a simple pipeline report."""
        monkeypatch.setenv("MINI_CI_REPORT_DIR", str(tmp_path))

        start_time = datetime.now() - timedelta(minutes=5)
        end_time = datetime.now()

        pipeline_result = {
            "name": "test-pipeline",
            "start_time": start_time,
            "end_time": end_time,
            "status": "success",
            "stages": [
                {
                    "name": "build",
                    "start_time": start_time,
                    "end_time": end_time,
                    "status": "success",
                    "steps": [
                        {
                            "name": "compile",
                            "stage": "build",
                            "start_time": start_time,
                            "end_time": end_time,
                            "returncode": 0,
                            "skipped": False,
                            "allow_failure": False,
                            "success": True
                        }
                    ]
                }
            ],
            "all_steps": [
                {
                    "name": "compile",
                    "stage": "build",
                    "start_time": start_time,
                    "end_time": end_time,
                    "returncode": 0,
                    "skipped": False,
                    "allow_failure": False,
                    "success": True
                }
            ]
        }

        report_path = generate_report(pipeline_result)

        # Check file was created
        assert report_path.exists()
        assert report_path.name == "pipeline-report.json"

        # Check file contents
        with open(report_path, 'r') as f:
            report = json.load(f)

        assert report["pipeline"]["name"] == "test-pipeline"
        assert report["pipeline"]["status"] == "success"
        assert "duration_seconds" in report["pipeline"]
        assert len(report["stages"]) == 1
        assert report["stages"][0]["name"] == "build"
        assert len(report["stages"][0]["steps"]) == 1
        assert report["stages"][0]["steps"][0]["name"] == "compile"
        assert report["stages"][0]["steps"][0]["status"] == "success"

    def test_generate_report_with_failed_steps(self, tmp_path, monkeypatch):
        """Test report generation with failed steps."""
        monkeypatch.setenv("MINI_CI_REPORT_DIR", str(tmp_path))

        start_time = datetime.now() - timedelta(minutes=5)
        end_time = datetime.now()

        pipeline_result = {
            "name": "test-pipeline",
            "start_time": start_time,
            "end_time": end_time,
            "status": "failed",
            "stages": [
                {
                    "name": "test",
                    "start_time": start_time,
                    "end_time": end_time,
                    "status": "failed",
                    "steps": [
                        {
                            "name": "test-step",
                            "stage": "test",
                            "start_time": start_time,
                            "end_time": end_time,
                            "returncode": 1,
                            "skipped": False,
                            "allow_failure": False,
                            "success": False
                        }
                    ]
                }
            ],
            "all_steps": [
                {
                    "name": "test-step",
                    "stage": "test",
                    "start_time": start_time,
                    "end_time": end_time,
                    "returncode": 1,
                    "skipped": False,
                    "allow_failure": False,
                    "success": False
                }
            ]
        }

        report_path = generate_report(pipeline_result)
        with open(report_path, 'r') as f:
            report = json.load(f)

        assert report["stages"][0]["steps"][0]["status"] == "failed"
        assert report["summary"]["failed"] == 1
        assert report["summary"]["successful"] == 0

    def test_generate_report_with_allowed_failures(self, tmp_path, monkeypatch):
        """Test report generation with allow_failure steps."""
        monkeypatch.setenv("MINI_CI_REPORT_DIR", str(tmp_path))

        start_time = datetime.now() - timedelta(minutes=5)
        end_time = datetime.now()

        pipeline_result = {
            "name": "test-pipeline",
            "start_time": start_time,
            "end_time": end_time,
            "status": "success",
            "stages": [
                {
                    "name": "build",
                    "start_time": start_time,
                    "end_time": end_time,
                    "status": "success",
                    "steps": [
                        {
                            "name": "maybe-fail",
                            "stage": "build",
                            "start_time": start_time,
                            "end_time": end_time,
                            "returncode": 1,
                            "skipped": False,
                            "allow_failure": True,
                            "success": True  # allow_failure makes it "success" for pipeline
                        }
                    ]
                }
            ],
            "all_steps": [
                {
                    "name": "maybe-fail",
                    "stage": "build",
                    "start_time": start_time,
                    "end_time": end_time,
                    "returncode": 1,
                    "skipped": False,
                    "allow_failure": True,
                    "success": True
                }
            ]
        }

        report_path = generate_report(pipeline_result)
        with open(report_path, 'r') as f:
            report = json.load(f)

        step_report = report["stages"][0]["steps"][0]
        assert step_report["status"] == "failed_but_allowed"
        assert report["summary"]["failed_but_allowed"] == 1

    def test_generate_report_with_skipped_steps(self, tmp_path, monkeypatch):
        """Test report generation with skipped steps."""
        monkeypatch.setenv("MINI_CI_REPORT_DIR", str(tmp_path))

        start_time = datetime.now() - timedelta(minutes=5)
        end_time = datetime.now()

        pipeline_result = {
            "name": "test-pipeline",
            "start_time": start_time,
            "end_time": end_time,
            "status": "success",
            "stages": [
                {
                    "name": "build",
                    "start_time": start_time,
                    "end_time": end_time,
                    "status": "success",
                    "steps": [
                        {
                            "name": "skipped-step",
                            "stage": "build",
                            "start_time": start_time,
                            "end_time": end_time,
                            "returncode": 0,
                            "skipped": True,
                            "allow_failure": False,
                            "success": True
                        }
                    ]
                }
            ],
            "all_steps": [
                {
                    "name": "skipped-step",
                    "stage": "build",
                    "start_time": start_time,
                    "end_time": end_time,
                    "returncode": 0,
                    "skipped": True,
                    "allow_failure": False,
                    "success": True
                }
            ]
        }

        report_path = generate_report(pipeline_result)
        with open(report_path, 'r') as f:
            report = json.load(f)

        assert report["stages"][0]["steps"][0]["status"] == "skipped"
        assert report["summary"]["skipped"] == 1

    def test_generate_report_summary_statistics(self, tmp_path, monkeypatch):
        """Test that summary statistics are correctly calculated."""
        monkeypatch.setenv("MINI_CI_REPORT_DIR", str(tmp_path))

        start_time = datetime.now() - timedelta(minutes=10)
        end_time = datetime.now()

        pipeline_result = {
            "name": "test-pipeline",
            "start_time": start_time,
            "end_time": end_time,
            "status": "success",
            "stages": [
                {
                    "name": "stage1",
                    "start_time": start_time,
                    "end_time": end_time,
                    "status": "success",
                    "steps": [
                        {
                            "name": "success-step",
                            "stage": "stage1",
                            "start_time": start_time,
                            "end_time": end_time,
                            "returncode": 0,
                            "skipped": False,
                            "allow_failure": False,
                            "success": True
                        },
                        {
                            "name": "skipped-step",
                            "stage": "stage1",
                            "start_time": start_time,
                            "end_time": end_time,
                            "returncode": 0,
                            "skipped": True,
                            "allow_failure": False,
                            "success": True
                        }
                    ]
                },
                {
                    "name": "stage2",
                    "start_time": start_time,
                    "end_time": end_time,
                    "status": "success",
                    "steps": [
                        {
                            "name": "allowed-fail",
                            "stage": "stage2",
                            "start_time": start_time,
                            "end_time": end_time,
                            "returncode": 1,
                            "skipped": False,
                            "allow_failure": True,
                            "success": True
                        }
                    ]
                }
            ],
            "all_steps": [
                {
                    "name": "success-step",
                    "stage": "stage1",
                    "start_time": start_time,
                    "end_time": end_time,
                    "returncode": 0,
                    "skipped": False,
                    "allow_failure": False,
                    "success": True
                },
                {
                    "name": "skipped-step",
                    "stage": "stage1",
                    "start_time": start_time,
                    "end_time": end_time,
                    "returncode": 0,
                    "skipped": True,
                    "allow_failure": False,
                    "success": True
                },
                {
                    "name": "allowed-fail",
                    "stage": "stage2",
                    "start_time": start_time,
                    "end_time": end_time,
                    "returncode": 1,
                    "skipped": False,
                    "allow_failure": True,
                    "success": True
                }
            ]
        }

        report_path = generate_report(pipeline_result)
        with open(report_path, 'r') as f:
            report = json.load(f)

        summary = report["summary"]
        assert summary["total_steps"] == 3
        assert summary["successful"] == 1
        assert summary["skipped"] == 1
        assert summary["failed_but_allowed"] == 1
        assert summary["failed"] == 0
        assert summary["total_duration_seconds"] > 0

    def test_generate_report_unnamed_pipeline(self, tmp_path, monkeypatch):
        """Test report generation with unnamed pipeline."""
        monkeypatch.setenv("MINI_CI_REPORT_DIR", str(tmp_path))

        start_time = datetime.now() - timedelta(minutes=1)
        end_time = datetime.now()

        pipeline_result = {
            "name": None,
            "start_time": start_time,
            "end_time": end_time,
            "status": "success",
            "stages": [],
            "all_steps": []
        }

        report_path = generate_report(pipeline_result)
        with open(report_path, 'r') as f:
            report = json.load(f)

        assert report["pipeline"]["name"] == "unnamed"
