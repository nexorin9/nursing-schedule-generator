"""Tests for export utilities."""

import pytest
from pathlib import Path
import json
import csv
from utils.export import export_json, export_csv, export_schedule


class TestExport:
    """Test data export utilities."""

    def test_export_json_basic(self, tmp_path):
        """Test basic JSON export."""
        schedule = {
            "execution_slots": [
                {"order_id": "O001", "execution_time": "10:00"},
                {"order_id": "O002", "execution_time": "14:00"},
            ]
        }
        output_file = tmp_path / "schedule.json"
        export_json(schedule, str(output_file))

        assert output_file.exists()
        with open(output_file, encoding="utf-8") as f:
            data = json.load(f)
        assert len(data["execution_slots"]) == 2

    def test_export_json_creates_directories(self, tmp_path):
        """Test that export_json creates parent directories."""
        schedule = {"execution_slots": []}
        output_file = tmp_path / "subdir" / "schedule.json"
        export_json(schedule, str(output_file))
        assert output_file.exists()

    def test_export_csv_basic(self, tmp_path):
        """Test basic CSV export."""
        schedule = {
            "execution_slots": [
                {
                    "day": "2024-01-01",
                    "shift_type": "day",
                    "nurse_id": "N001",
                    "nurse_name": "护士A",
                    "patient_id": "P001",
                    "patient_name": "患者A",
                    "order_id": "O001",
                    "order_name": "头孢克肟",
                    "execution_time": "10:00",
                    "duration_minutes": 30,
                    "status": "已完成"
                }
            ]
        }
        output_file = tmp_path / "schedule.csv"
        export_csv(schedule, str(output_file))

        assert output_file.exists()
        # Read with UTF-8-sig encoding
        with open(output_file, encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            rows = list(reader)
            assert len(rows) == 2  # header + 1 data row
            assert rows[0][0] == "日期"

    def test_export_csv_no_header(self, tmp_path):
        """Test CSV export without header."""
        schedule = {
            "execution_slots": [
                {"day": "2024-01-01", "execution_time": "10:00"}
            ]
        }
        output_file = tmp_path / "schedule.csv"
        export_csv(schedule, str(output_file), include_header=False)

        with open(output_file, encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            rows = list(reader)
            assert len(rows) == 1  # only data row, no header

    def test_export_schedule_json(self, tmp_path):
        """Test export_schedule with JSON format."""
        schedule = {"execution_slots": []}
        output_file = tmp_path / "schedule.json"
        export_schedule(schedule, str(output_file), format="json")
        assert output_file.exists()

    def test_export_schedule_csv(self, tmp_path):
        """Test export_schedule with CSV format."""
        schedule = {"execution_slots": []}
        output_file = tmp_path / "schedule.csv"
        export_schedule(schedule, str(output_file), format="csv")
        assert output_file.exists()

    def test_export_schedule_invalid_format(self, tmp_path):
        """Test export_schedule with invalid format."""
        schedule = {"execution_slots": []}
        output_file = tmp_path / "schedule.txt"
        with pytest.raises(ValueError) as exc_info:
            export_schedule(schedule, str(output_file), format="invalid")
        assert "Unsupported format" in str(exc_info.value)

    def test_export_json_unicode(self, tmp_path):
        """Test JSON export with Chinese characters."""
        schedule = {
            "execution_slots": [
                {
                    "nurse_name": "护士张三",
                    "patient_name": "患者李四",
                    "order_name": "头孢克肟"
                }
            ]
        }
        output_file = tmp_path / "schedule.json"
        export_json(schedule, str(output_file))

        with open(output_file, encoding="utf-8") as f:
            data = json.load(f)
        assert data["execution_slots"][0]["nurse_name"] == "护士张三"

    def test_export_csv_unicode(self, tmp_path):
        """Test CSV export with Chinese characters."""
        schedule = {
            "execution_slots": [
                {
                    "day": "2024-01-01",
                    "shift_type": "白班",
                    "nurse_id": "N001",
                    "nurse_name": "护士张三",
                    "patient_id": "P001",
                    "patient_name": "患者李四",
                    "order_id": "O001",
                    "order_name": "头孢克肟",
                    "execution_time": "10:00",
                    "duration_minutes": 30,
                    "status": "已完成"
                }
            ]
        }
        output_file = tmp_path / "schedule.csv"
        export_csv(schedule, str(output_file))

        with open(output_file, encoding="utf-8-sig") as f:
            content = f.read()
        assert "护士张三" in content
        assert "患者李四" in content

    def test_export_empty_schedule(self, tmp_path):
        """Test exporting empty schedule."""
        schedule = {"execution_slots": []}
        output_file = tmp_path / "schedule.json"
        export_json(schedule, str(output_file))

        with open(output_file, encoding="utf-8") as f:
            data = json.load(f)
        assert data["execution_slots"] == []