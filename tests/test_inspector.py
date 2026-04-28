"""Tests for schedule-inspector command."""

import json
import tempfile
from pathlib import Path

import pytest
from click.testing import CliRunner
from rich.console import Console

from cli.commands.schedule_inspector import (
    analyze_nurse_task_distribution,
    calculate_workload_stats,
    determine_shift_type,
    detect_abnormal_tasks,
    generate_abnormal_panel,
    generate_interval_stats_table,
    generate_nurse_detail_table,
    generate_overall_stats_panel,
    load_nurses_from_json,
    load_orders_from_json,
    load_schedule_from_csv,
    load_schedule_from_json,
    calculate_interval_minutes,
    time_to_minutes,
)


@pytest.fixture
def sample_schedule():
    """Sample schedule data for testing."""
    return [
        {"order_id": "O001", "nurse_id": "N001", "patient_id": "P001", "execution_time": "08:00", "duration_minutes": 15, "day_index": 0, "shift_type": "day"},
        {"order_id": "O002", "nurse_id": "N001", "patient_id": "P002", "execution_time": "09:00", "duration_minutes": 15, "day_index": 0, "shift_type": "day"},
        {"order_id": "O003", "nurse_id": "N002", "patient_id": "P001", "execution_time": "16:00", "duration_minutes": 15, "day_index": 0, "shift_type": "evening"},
        {"order_id": "O004", "nurse_id": "N001", "patient_id": "P003", "execution_time": "02:00", "duration_minutes": 60, "day_index": 1, "shift_type": "night"},
        {"order_id": "O005", "nurse_id": "N002", "patient_id": "P002", "execution_time": "23:00", "duration_minutes": 15, "day_index": 0, "shift_type": "night"},
    ]


@pytest.fixture
def sample_nurses():
    """Sample nurses data for testing."""
    return {
        "N001": {"id": "N001", "name": "张玲", "station_id": "S001", "shift_type": "day"},
        "N002": {"id": "N002", "name": "王磊", "station_id": "S001", "shift_type": "evening"},
    }


@pytest.fixture
def sample_orders():
    """Sample orders data for testing."""
    return {
        "O001": {"id": "O001", "drug_name": "阿司匹林", "interval_hours": 4},
        "O002": {"id": "O002", "drug_name": "布洛芬", "interval_hours": 6},
        "O003": {"id": "O003", "drug_name": "维生素C", "interval_hours": 8},
    }


@pytest.fixture
def cli_runner():
    """CLI runner for testing."""
    return CliRunner()


class TestTimeUtilities:
    """Tests for time utility functions."""

    def test_time_to_minutes(self):
        assert time_to_minutes("08:00") == 480
        assert time_to_minutes("00:00") == 0
        assert time_to_minutes("23:59") == 1439
        assert time_to_minutes("12:30") == 750

    def test_calculate_interval_minutes(self):
        assert calculate_interval_minutes(["08:00", "09:00", "10:00"]) == [60, 60]
        assert calculate_interval_minutes(["08:00", "08:30"]) == [30]
        assert calculate_interval_minutes(["23:00", "00:30"]) == [90]  # 跨天
        assert calculate_interval_minutes(["08:00"]) == []

    def test_determine_shift_type(self):
        assert determine_shift_type("08:00") == "day"
        assert determine_shift_type("12:00") == "day"
        assert determine_shift_type("15:59") == "day"
        assert determine_shift_type("16:00") == "evening"
        assert determine_shift_type("20:00") == "evening"
        assert determine_shift_type("23:59") == "night"
        assert determine_shift_type("00:00") == "night"
        assert determine_shift_type("03:00") == "night"
        assert determine_shift_type("07:59") == "night"


class TestLoadFunctions:
    """Tests for data loading functions."""

    def test_load_schedule_from_json(self, tmp_path):
        schedule_data = {"schedule": [{"order_id": "O001"}], "nurses": [], "orders": []}
        file_path = tmp_path / "schedule.json"
        file_path.write_text(json.dumps(schedule_data, ensure_ascii=False), encoding="utf-8")

        result = load_schedule_from_json(str(file_path))
        assert result["schedule"] == [{"order_id": "O001"}]

    def test_load_schedule_from_json_slots(self, tmp_path):
        schedule_data = {"slots": [{"order_id": "O001"}]}
        file_path = tmp_path / "schedule.json"
        file_path.write_text(json.dumps(schedule_data, ensure_ascii=False), encoding="utf-8")

        result = load_schedule_from_json(str(file_path))
        assert result.get("slots") == [{"order_id": "O001"}]

    def test_load_schedule_from_csv(self, tmp_path):
        csv_content = "order_id,nurse_id,patient_id,execution_time,duration_minutes,day_index,shift_type\nO001,N001,P001,08:00,15,0,day\n"
        file_path = tmp_path / "schedule.csv"
        file_path.write_text(csv_content, encoding="utf-8-sig")

        result = load_schedule_from_csv(str(file_path))
        assert len(result) == 1
        assert result[0]["order_id"] == "O001"
        assert result[0]["nurse_id"] == "N001"

    def test_load_nurses_from_json(self, tmp_path):
        nurses_data = [{"id": "N001", "name": "张玲"}]
        file_path = tmp_path / "nurses.json"
        file_path.write_text(json.dumps(nurses_data, ensure_ascii=False), encoding="utf-8")

        result = load_nurses_from_json(str(file_path))
        assert "N001" in result
        assert result["N001"]["name"] == "张玲"

    def test_load_orders_from_json(self, tmp_path):
        orders_data = {"orders": [{"id": "O001", "drug_name": "阿司匹林"}]}
        file_path = tmp_path / "orders.json"
        file_path.write_text(json.dumps(orders_data, ensure_ascii=False), encoding="utf-8")

        result = load_orders_from_json(str(file_path))
        assert "O001" in result
        assert result["O001"]["drug_name"] == "阿司匹林"


class TestAnalysisFunctions:
    """Tests for analysis functions."""

    def test_analyze_nurse_task_distribution(self, sample_schedule):
        result = analyze_nurse_task_distribution(sample_schedule)

        assert "N001" in result
        assert "N002" in result
        assert result["N001"]["total"] == 3
        assert result["N002"]["total"] == 2

        # N001 should have day and night shifts
        assert result["N001"]["by_shift"]["day"] == 2
        assert result["N001"]["by_shift"]["night"] == 1

        # N002 should have evening and night shifts
        assert result["N002"]["by_shift"]["evening"] == 1
        assert result["N002"]["by_shift"]["night"] == 1

    def test_calculate_workload_stats(self, sample_schedule):
        nurse_stats = analyze_nurse_task_distribution(sample_schedule)
        result = calculate_workload_stats(nurse_stats)

        assert result["mean"] == 2.5  # (3 + 2) / 2
        assert result["min"] == 2
        assert result["max"] == 3

    def test_calculate_workload_stats_empty(self):
        result = calculate_workload_stats({})
        assert result == {}

    def test_detect_abnormal_tasks(self, sample_schedule, sample_nurses, sample_orders):
        nurse_stats = analyze_nurse_task_distribution(sample_schedule)
        result = detect_abnormal_tasks(
            sample_schedule,
            nurse_stats,
            sample_orders,
            duration_threshold=60,
            tasks_per_shift_threshold=8,
        )

        # Should detect the long task (60 minutes)
        long_tasks = [t for t in result if t["type"] == "long_duration"]
        assert len(long_tasks) == 1
        assert long_tasks[0]["duration"] == 60

    def test_detect_abnormal_overload(self, sample_schedule, sample_nurses, sample_orders):
        # Create schedule with overloaded nurse
        overloaded_schedule = [
            {"order_id": f"O{i:03d}", "nurse_id": "N001", "patient_id": "P001",
             "execution_time": f"{h:02d}:00", "duration_minutes": 15, "day_index": 0, "shift_type": "day"}
            for i, h in enumerate(range(8, 17))  # 9 tasks in day shift
        ]

        nurse_stats = analyze_nurse_task_distribution(overloaded_schedule)
        result = detect_abnormal_tasks(
            overloaded_schedule,
            nurse_stats,
            sample_orders,
            duration_threshold=60,
            tasks_per_shift_threshold=8,
        )

        overload_tasks = [t for t in result if t["type"] == "overload"]
        assert len(overload_tasks) == 1

    def test_detect_abnormal_night_frequency(self, sample_schedule, sample_nurses, sample_orders):
        # Create schedule with many night tasks for one nurse
        night_schedule = [
            {"order_id": f"O{i:03d}", "nurse_id": "N001", "patient_id": "P001",
             "execution_time": f"{h:02d}:00", "duration_minutes": 15, "day_index": 0, "shift_type": "night"}
            for i, h in enumerate([22, 23, 0, 1, 2, 3, 4])  # 7 night tasks
        ]

        nurse_stats = analyze_nurse_task_distribution(night_schedule)
        result = detect_abnormal_tasks(
            night_schedule,
            nurse_stats,
            sample_orders,
            duration_threshold=60,
            tasks_per_shift_threshold=8,
        )

        night_tasks = [t for t in result if t["type"] == "night_frequency"]
        assert len(night_tasks) == 1
        assert night_tasks[0]["night_count"] == 7


class TestReportGeneration:
    """Tests for report generation functions."""

    def test_generate_overall_stats_panel(self, sample_schedule):
        nurse_stats = analyze_nurse_task_distribution(sample_schedule)
        workload_stats = calculate_workload_stats(nurse_stats)

        result = generate_overall_stats_panel(sample_schedule, nurse_stats, workload_stats)

        assert result is not None
        assert "排班总体统计" in result.title

    def test_generate_nurse_detail_table(self, sample_schedule, sample_nurses):
        nurse_stats = analyze_nurse_task_distribution(sample_schedule)
        workload_stats = calculate_workload_stats(nurse_stats)

        result = generate_nurse_detail_table(nurse_stats, sample_nurses, workload_stats)

        assert result is not None
        assert "护士任务分布详情" in result.title

    def test_generate_interval_stats_table(self, sample_schedule, sample_orders):
        # Add multiple executions for same order
        schedule_with_intervals = [
            {"order_id": "O001", "nurse_id": "N001", "patient_id": "P001", "execution_time": "08:00", "duration_minutes": 15, "day_index": 0, "shift_type": "day"},
            {"order_id": "O001", "nurse_id": "N001", "patient_id": "P001", "execution_time": "12:00", "duration_minutes": 15, "day_index": 0, "shift_type": "day"},
            {"order_id": "O001", "nurse_id": "N001", "patient_id": "P001", "execution_time": "16:00", "duration_minutes": 15, "day_index": 0, "shift_type": "day"},
        ]

        result = generate_interval_stats_table(schedule_with_intervals, sample_orders)

        assert result is not None
        assert "医嘱执行间隔统计" in result.title

    def test_generate_abnormal_panel_no_abnormal(self):
        result = generate_abnormal_panel([])
        assert result is None

    def test_generate_abnormal_panel_with_abnormal(self):
        abnormal_tasks = [
            {"type": "long_duration", "severity": "warning", "description": "任务执行时长60分钟"},
        ]

        result = generate_abnormal_panel(abnormal_tasks)

        assert result is not None
        assert "异常检测结果" in result.title


class TestCLIIntegration:
    """Integration tests for CLI command."""

    def test_inspector_help(self, cli_runner):
        from cli.main import cli

        result = cli_runner.invoke(cli, ["schedule-inspector", "--help"])
        assert result.exit_code == 0
        assert "排班结果统计分析" in result.output

    def test_inspector_with_json_file(self, cli_runner, tmp_path):
        from cli.main import cli

        # Create test schedule file
        schedule_data = {
            "schedule": [
                {"order_id": "O001", "nurse_id": "N001", "patient_id": "P001", "execution_time": "08:00", "duration_minutes": 15, "day_index": 0},
                {"order_id": "O002", "nurse_id": "N001", "patient_id": "P002", "execution_time": "09:00", "duration_minutes": 15, "day_index": 0},
                {"order_id": "O003", "nurse_id": "N002", "patient_id": "P001", "execution_time": "16:00", "duration_minutes": 15, "day_index": 0},
            ],
            "nurses": [
                {"id": "N001", "name": "张玲"},
                {"id": "N002", "name": "王磊"},
            ],
            "orders": [
                {"id": "O001", "drug_name": "阿司匹林"},
                {"id": "O002", "drug_name": "布洛芬"},
                {"id": "O003", "drug_name": "维生素C"},
            ],
        }
        schedule_file = tmp_path / "schedule.json"
        schedule_file.write_text(json.dumps(schedule_data, ensure_ascii=False), encoding="utf-8")

        result = cli_runner.invoke(cli, ["schedule-inspector", "-s", str(schedule_file)])
        assert result.exit_code == 0
        assert "排班总体统计" in result.output
        assert "护士任务分布详情" in result.output

    def test_inspector_with_csv_file(self, cli_runner, tmp_path):
        from cli.main import cli

        # Create test CSV file
        csv_content = "order_id,nurse_id,patient_id,execution_time,duration_minutes,day_index,shift_type\nO001,N001,P001,08:00,15,0,day\n"
        csv_file = tmp_path / "schedule.csv"
        csv_file.write_text(csv_content, encoding="utf-8-sig")

        result = cli_runner.invoke(cli, ["schedule-inspector", "-s", str(csv_file)])
        assert result.exit_code == 0
        assert "排班总体统计" in result.output

    def test_inspector_with_output_file(self, cli_runner, tmp_path):
        from cli.main import cli

        schedule_data = {"schedule": [{"order_id": "O001", "nurse_id": "N001", "patient_id": "P001", "execution_time": "08:00", "duration_minutes": 15, "day_index": 0}]}
        schedule_file = tmp_path / "schedule.json"
        schedule_file.write_text(json.dumps(schedule_data, ensure_ascii=False), encoding="utf-8")

        output_file = tmp_path / "report.txt"

        result = cli_runner.invoke(cli, ["schedule-inspector", "-s", str(schedule_file), "-o", str(output_file)])
        assert result.exit_code == 0
        assert output_file.exists()

    def test_inspector_show_intervals(self, cli_runner, tmp_path):
        from cli.main import cli

        schedule_data = {
            "schedule": [
                {"order_id": "O001", "nurse_id": "N001", "patient_id": "P001", "execution_time": "08:00", "duration_minutes": 15, "day_index": 0},
                {"order_id": "O001", "nurse_id": "N001", "patient_id": "P001", "execution_time": "12:00", "duration_minutes": 15, "day_index": 0},
                {"order_id": "O001", "nurse_id": "N001", "patient_id": "P001", "execution_time": "16:00", "duration_minutes": 15, "day_index": 0},
            ],
            "orders": [{"id": "O001", "drug_name": "阿司匹林"}],
        }
        schedule_file = tmp_path / "schedule.json"
        schedule_file.write_text(json.dumps(schedule_data, ensure_ascii=False), encoding="utf-8")

        result = cli_runner.invoke(cli, ["schedule-inspector", "-s", str(schedule_file), "--show-intervals"])
        assert result.exit_code == 0
        assert "医嘱执行间隔统计" in result.output

    def test_inspector_no_abnormal(self, cli_runner, tmp_path):
        from cli.main import cli

        schedule_data = {"schedule": [{"order_id": "O001", "nurse_id": "N001", "patient_id": "P001", "execution_time": "08:00", "duration_minutes": 15, "day_index": 0}]}
        schedule_file = tmp_path / "schedule.json"
        schedule_file.write_text(json.dumps(schedule_data, ensure_ascii=False), encoding="utf-8")

        result = cli_runner.invoke(cli, ["schedule-inspector", "-s", str(schedule_file), "--no-abnormal"])
        assert result.exit_code == 0

    def test_inspector_empty_schedule(self, cli_runner, tmp_path):
        from cli.main import cli

        schedule_data = {"schedule": []}
        schedule_file = tmp_path / "schedule.json"
        schedule_file.write_text(json.dumps(schedule_data, ensure_ascii=False), encoding="utf-8")

        result = cli_runner.invoke(cli, ["schedule-inspector", "-s", str(schedule_file)])
        assert result.exit_code == 0
        assert "排班数据为空" in result.output

    def test_inspector_unsupported_format(self, cli_runner, tmp_path):
        from cli.main import cli

        schedule_file = tmp_path / "schedule.txt"
        schedule_file.write_text("dummy content", encoding="utf-8")

        result = cli_runner.invoke(cli, ["schedule-inspector", "-s", str(schedule_file)])
        assert result.exit_code == 1
        assert "不支持的文件格式" in result.output