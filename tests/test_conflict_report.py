"""Integration tests for the conflict-report command."""

import json
import tempfile
from pathlib import Path

from click.testing import CliRunner

from cli.main import cli


class TestConflictReportCommand:
    """Test the conflict-report CLI command."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    def test_conflict_report_help(self):
        """Test conflict-report command --help works."""
        result = self.runner.invoke(cli, ["conflict-report", "--help"])
        assert result.exit_code == 0
        assert "分析排班冲突并生成报告" in result.output
        assert "--schedule" in result.output
        assert "--output" in result.output

    def test_conflict_report_basic(self):
        """Test basic conflict analysis from schedule JSON."""
        schedule_data = {
            "schedule": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "08:00",
                    "execution_minutes": 480,
                    "duration_minutes": 15,
                    "day_index": 0,
                    "shift_type": "day",
                },
                {
                    "order_id": "O002",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "08:20",
                    "execution_minutes": 500,
                    "duration_minutes": 20,
                    "day_index": 0,
                    "shift_type": "day",
                },
            ],
            "statistics": {
                "total_tasks": 2,
                "unique_nurses": 1,
            },
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                [
                    "conflict-report",
                    "--schedule", schedule_path,
                ],
            )

            assert result.exit_code == 0, f"Command failed: {result.output}"
            assert "冲突" in result.output or "分析" in result.output

    def test_conflict_report_empty_schedule(self):
        """Test conflict report with empty schedule."""
        schedule_data = {
            "schedule": [],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                [
                    "conflict-report",
                    "--schedule", schedule_path,
                ],
            )

            assert result.exit_code == 0
            assert "空" in result.output or "无冲突" in result.output

    def test_conflict_report_with_data(self):
        """Test conflict report with separate data file."""
        schedule_data = {
            "schedule": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "10:00",
                    "execution_minutes": 600,
                    "duration_minutes": 30,
                    "day_index": 1,
                    "shift_type": "day",
                },
            ],
        }

        data_content = {
            "orders": [
                {
                    "id": "O001",
                    "patient_id": "P001",
                    "patient_name": "张三",
                    "drug_name": "头孢",
                    "dosage": "0.5g",
                    "unit": "g",
                    "interval_hours": 8,
                    "preferred_window_start": "08:00",
                    "preferred_window_end": "12:00",
                    "route": "静滴",
                },
            ],
            "nurses": [
                {"id": "N001", "name": "护士甲", "station_id": "S001", "shift_type": "day"},
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")
            data_path = str(Path(tmpdir) / "data.json")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            with open(data_path, "w", encoding="utf-8") as f:
                json.dump(data_content, f)

            result = self.runner.invoke(
                cli,
                [
                    "conflict-report",
                    "--schedule", schedule_path,
                    "--data", data_path,
                ],
            )

            assert result.exit_code == 0

    def test_conflict_report_verbose(self):
        """Test conflict report with verbose flag."""
        schedule_data = {
            "schedule": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "08:00",
                    "execution_minutes": 480,
                    "duration_minutes": 15,
                    "day_index": 0,
                    "shift_type": "day",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                [
                    "conflict-report",
                    "--schedule", schedule_path,
                    "--verbose",
                ],
            )

            assert result.exit_code == 0

    def test_conflict_report_output_file(self):
        """Test conflict report saves to output file."""
        schedule_data = {
            "schedule": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "08:00",
                    "execution_minutes": 480,
                    "duration_minutes": 15,
                    "day_index": 0,
                    "shift_type": "day",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")
            output_path = str(Path(tmpdir) / "conflict_report.json")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                [
                    "conflict-report",
                    "--schedule", schedule_path,
                    "--output", output_path,
                ],
            )

            assert result.exit_code == 0
            assert Path(output_path).exists()

            # Verify output is valid JSON
            with open(output_path, "r", encoding="utf-8") as f:
                report = json.load(f)
            assert "type" in report

    def test_conflict_report_nurse_overload(self):
        """Test detection of nurse overload."""
        # Create schedule with one nurse having many tasks in day shift
        # Use times within day shift (08:00-16:00) to avoid time conflicts
        schedule_data = {
            "schedule": [
                {
                    "order_id": f"O{i:03d}",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": f"{8 + i}:00",
                    "execution_minutes": (8 + i) * 60,
                    "duration_minutes": 15,
                    "day_index": 0,
                    "shift_type": "day",
                }
                for i in range(12)  # 12 tasks for one nurse, all within day shift (08:00-19:00)
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                [
                    "conflict-report",
                    "--schedule", schedule_path,
                ],
            )

            assert result.exit_code == 0, f"Command failed: {result.output}"
            # Should detect overload
            assert "超负荷" in result.output or "超过" in result.output or "最繁忙" in result.output

    def test_conflict_report_time_conflict(self):
        """Test detection of time conflicts."""
        # Create schedule with two tasks too close together
        schedule_data = {
            "schedule": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "08:00",
                    "execution_minutes": 480,
                    "duration_minutes": 15,
                    "day_index": 0,
                    "shift_type": "day",
                },
                {
                    "order_id": "O002",
                    "nurse_id": "N001",
                    "patient_id": "P002",
                    "execution_time": "08:15",  # Only 15 minutes apart
                    "execution_minutes": 495,
                    "duration_minutes": 20,
                    "day_index": 0,
                    "shift_type": "day",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                [
                    "conflict-report",
                    "--schedule", schedule_path,
                ],
            )

            assert result.exit_code == 0
            # Should detect time conflict
            assert "间隔" in result.output or "冲突" in result.output

    def test_conflict_report_nonexistent_file(self):
        """Test conflict-report with nonexistent file."""
        result = self.runner.invoke(
            cli,
            [
                "conflict-report",
                "--schedule", "/nonexistent/path/schedule.json",
            ],
        )

        assert result.exit_code != 0
        assert "Error" in result.output or "not exist" in result.output