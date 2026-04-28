"""Integration tests for the export-csv command."""

import csv
import json
import tempfile
from pathlib import Path

from click.testing import CliRunner

from cli.main import cli


class TestExportCsvCommand:
    """Test the export-csv CLI command."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    def test_export_csv_help(self):
        """Test export-csv command --help works."""
        result = self.runner.invoke(cli, ["export-csv", "--help"])
        assert result.exit_code == 0
        assert "导出排班时间表为CSV格式" in result.output
        assert "--schedule" in result.output
        assert "--output" in result.output

    def test_export_csv_basic(self):
        """Test basic CSV export from JSON schedule."""
        # Create a minimal schedule JSON
        schedule_data = {
            "schedule": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "08:00",
                    "duration_minutes": 15,
                    "day_index": 0,
                    "shift_type": "day",
                },
                {
                    "order_id": "O002",
                    "nurse_id": "N002",
                    "patient_id": "P002",
                    "execution_time": "14:00",
                    "duration_minutes": 20,
                    "day_index": 0,
                    "shift_type": "evening",
                },
            ],
            "nurses": [
                {"id": "N001", "name": "护士甲", "station_id": "S001", "shift_type": "day"},
                {"id": "N002", "name": "护士乙", "station_id": "S001", "shift_type": "evening"},
            ],
            "orders": [
                {"id": "O001", "patient_id": "P001", "drug_name": "阿司匹林", "interval_hours": 8},
                {"id": "O002", "patient_id": "P002", "drug_name": "维生素C", "interval_hours": 12},
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")
            output_path = str(Path(tmpdir) / "output.csv")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                [
                    "export-csv",
                    "--schedule", schedule_path,
                    "--output", output_path,
                ],
            )

            assert result.exit_code == 0, f"Command failed: {result.output}"
            assert Path(output_path).exists()

            # Verify CSV content
            with open(output_path, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            assert len(rows) == 2
            assert rows[0]["时间"] == "08:00"
            assert rows[0]["护士ID"] == "N001"
            assert rows[0]["护士姓名"] == "护士甲"
            assert rows[1]["时间"] == "14:00"
            assert rows[1]["护士ID"] == "N002"

    def test_export_csv_with_data_file(self):
        """Test CSV export with separate data file."""
        schedule_data = {
            "schedule": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "10:00",
                    "duration_minutes": 30,
                    "day_index": 1,
                    "shift_type": "day",
                },
            ],
        }

        data_file_content = {
            "nurses": [
                {"id": "N001", "name": "护士丙", "station_id": "S002", "shift_type": "day"},
            ],
            "orders": [
                {"id": "O001", "patient_id": "P001", "drug_name": "头孢", "interval_hours": 6},
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")
            data_path = str(Path(tmpdir) / "data.json")
            output_path = str(Path(tmpdir) / "output.csv")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            with open(data_path, "w", encoding="utf-8") as f:
                json.dump(data_file_content, f)

            result = self.runner.invoke(
                cli,
                [
                    "export-csv",
                    "--schedule", schedule_path,
                    "--data", data_path,
                    "--output", output_path,
                ],
            )

            assert result.exit_code == 0
            assert Path(output_path).exists()

            with open(output_path, "r", encoding="utf-8-sig") as f:
                content = f.read()

            assert "护士丙" in content
            assert "头孢" in content

    def test_export_csv_no_header(self):
        """Test CSV export without header row."""
        schedule_data = {
            "schedule": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "08:00",
                    "duration_minutes": 15,
                    "day_index": 0,
                    "shift_type": "day",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")
            output_path = str(Path(tmpdir) / "output.csv")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                [
                    "export-csv",
                    "--schedule", schedule_path,
                    "--output", output_path,
                    "--no-header",
                ],
            )

            assert result.exit_code == 0

            with open(output_path, "r", encoding="utf-8-sig") as f:
                first_line = f.readline()

            # Should not be a header
            assert "序号" not in first_line

    def test_export_csv_verbose(self):
        """Test export-csv with verbose flag."""
        schedule_data = {
            "schedule": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "08:00",
                    "duration_minutes": 15,
                    "day_index": 0,
                    "shift_type": "day",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")
            output_path = str(Path(tmpdir) / "output.csv")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                [
                    "export-csv",
                    "--schedule", schedule_path,
                    "--output", output_path,
                    "--verbose",
                ],
            )

            assert result.exit_code == 0
            assert "已导出" in result.output

    def test_export_csv_empty_schedule(self):
        """Test export with empty schedule shows warning."""
        schedule_data = {"schedule": []}

        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.json")
            output_path = str(Path(tmpdir) / "output.csv")

            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(schedule_data, f)

            result = self.runner.invoke(
                cli,
                [
                    "export-csv",
                    "--schedule", schedule_path,
                    "--output", output_path,
                ],
            )

            # Should warn but not crash
            assert "排班数据为空" in result.output

    def test_export_csv_unsupported_format(self):
        """Test export with unsupported file format."""
        with tempfile.TemporaryDirectory() as tmpdir:
            schedule_path = str(Path(tmpdir) / "schedule.txt")
            output_path = str(Path(tmpdir) / "output.csv")

            # Create a non-json/csv file
            with open(schedule_path, "w", encoding="utf-8") as f:
                f.write("not a valid format")

            result = self.runner.invoke(
                cli,
                [
                    "export-csv",
                    "--schedule", schedule_path,
                    "--output", output_path,
                ],
            )

            assert result.exit_code != 0
            assert "不支持" in result.output