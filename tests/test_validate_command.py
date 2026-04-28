"""Integration tests for the validate command."""

import json
import tempfile
from pathlib import Path

from click.testing import CliRunner

from cli.main import cli


class TestValidateCommand:
    """Test the validate CLI command."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    def test_validate_help(self):
        """Test validate command --help works."""
        result = self.runner.invoke(cli, ["validate", "--help"])
        assert result.exit_code == 0
        assert "验证排班约束" in result.output
        assert "--schedule" in result.output
        assert "--data" in result.output
        assert "--shift-config" in result.output
        assert "--max-tasks" in result.output
        assert "--output" in result.output
        assert "--verbose" in result.output

    def test_validate_missing_schedule_file(self):
        """Test validate with missing schedule file."""
        result = self.runner.invoke(
            cli,
            ["validate", "--schedule", "nonexistent.json"],
        )
        assert result.exit_code != 0

    def test_validate_empty_schedule(self):
        """Test validate with empty schedule file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create empty schedule
            empty_schedule = {
                "generated_at": "2024-01-01T00:00:00",
                "stats": {"total_tasks": 0},
                "schedule": [],
            }
            schedule_path = str(Path(tmpdir) / "empty_schedule.json")
            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(empty_schedule, f)

            result = self.runner.invoke(
                cli,
                ["validate", "--schedule", schedule_path],
            )
            # Should handle empty schedule gracefully
            assert "错误" in result.output or "验证" in result.output

    def test_validate_schedule_only(self):
        """Test validate with only schedule file (no orders/nurses data)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create schedule with minimal data
            schedule_data = {
                "generated_at": "2024-01-01T00:00:00",
                "stats": {"total_tasks": 5},
                "schedule": [
                    {
                        "order_id": "order_001",
                        "nurse_id": "nurse_001",
                        "patient_id": "patient_001",
                        "execution_time": "08:00",
                        "duration_minutes": 15,
                        "day_index": 0,
                        "shift_type": "day",
                    },
                    {
                        "order_id": "order_002",
                        "nurse_id": "nurse_001",
                        "patient_id": "patient_001",
                        "execution_time": "10:00",
                        "duration_minutes": 15,
                        "day_index": 0,
                        "shift_type": "day",
                    },
                ],
            }
            schedule_path = str(Path(tmpdir) / "schedule.json")
            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                ["validate", "--schedule", schedule_path],
            )
            # Should complete without crashing
            assert result.exit_code in [0, 1]
            assert "验证" in result.output or "错误" in result.output

    def test_validate_with_output_file(self):
        """Test validate with output file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create schedule with minimal data
            schedule_data = {
                "generated_at": "2024-01-01T00:00:00",
                "stats": {"total_tasks": 2},
                "schedule": [
                    {
                        "order_id": "order_001",
                        "nurse_id": "nurse_001",
                        "patient_id": "patient_001",
                        "execution_time": "08:00",
                        "duration_minutes": 15,
                        "day_index": 0,
                        "shift_type": "day",
                    },
                ],
            }
            schedule_path = str(Path(tmpdir) / "schedule.json")
            output_path = str(Path(tmpdir) / "validation_report.txt")
            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                ["validate", "--schedule", schedule_path, "--output", output_path],
            )
            # If validation output is written, the file should exist
            if result.exit_code == 0 and Path(output_path).exists():
                with open(output_path, "r", encoding="utf-8") as f:
                    content = f.read()
                assert "验证" in content

    def test_validate_verbose_flag(self):
        """Test validate with verbose flag."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create schedule with minimal data
            schedule_data = {
                "generated_at": "2024-01-01T00:00:00",
                "stats": {"total_tasks": 1},
                "schedule": [
                    {
                        "order_id": "order_001",
                        "nurse_id": "nurse_001",
                        "patient_id": "patient_001",
                        "execution_time": "08:00",
                        "duration_minutes": 15,
                        "day_index": 0,
                        "shift_type": "day",
                    },
                ],
            }
            schedule_path = str(Path(tmpdir) / "schedule.json")
            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                ["validate", "--schedule", schedule_path, "--verbose"],
            )
            # Should complete without crashing
            assert result.exit_code in [0, 1]
