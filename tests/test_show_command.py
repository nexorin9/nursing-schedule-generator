"""Tests for show-schedule command."""

import json
import tempfile
from pathlib import Path

import pytest
from click.testing import CliRunner

from cli.main import cli
from cli.commands.show_schedule import (
    load_schedule_from_json,
    load_schedule_from_csv,
    filter_schedule,
    sort_schedule,
    display_schedule_table,
    display_nurse_summary,
    display_shift_timeline,
)


@pytest.fixture
def sample_schedule_json():
    """创建临时JSON排班文件"""
    data = {
        "schedule": [
            {
                "order_id": "O00101",
                "nurse_id": "N001",
                "patient_id": "P001",
                "execution_time": "08:30",
                "duration_minutes": 15,
                "day_index": 0,
                "shift_type": "day",
            },
            {
                "order_id": "O00102",
                "nurse_id": "N001",
                "patient_id": "P001",
                "execution_time": "14:30",
                "duration_minutes": 15,
                "day_index": 0,
                "shift_type": "day",
            },
            {
                "order_id": "O00201",
                "nurse_id": "N002",
                "patient_id": "P002",
                "execution_time": "16:00",
                "duration_minutes": 20,
                "day_index": 0,
                "shift_type": "evening",
            },
            {
                "order_id": "O00301",
                "nurse_id": "N003",
                "patient_id": "P003",
                "execution_time": "00:30",
                "duration_minutes": 15,
                "day_index": 1,
                "shift_type": "night",
            },
        ],
        "nurses": [
            {"id": "N001", "name": "张三", "station_id": "S001", "shift_type": "day"},
            {"id": "N002", "name": "李四", "station_id": "S001", "shift_type": "evening"},
            {"id": "N003", "name": "王五", "station_id": "S001", "shift_type": "night"},
        ],
        "orders": [
            {"id": "O00101", "drug_name": "头孢克肟", "dosage": "0.1", "unit": "g"},
            {"id": "O00102", "drug_name": "奥美拉唑", "dosage": "20", "unit": "mg"},
            {"id": "O00201", "drug_name": "氨溴索", "dosage": "15", "unit": "ml"},
            {"id": "O00301", "drug_name": "胰岛素", "dosage": "10", "unit": "u"},
        ],
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(data, f)
        return f.name


@pytest.fixture
def sample_schedule_csv():
    """创建临时CSV排班文件"""
    csv_content = """order_id,nurse_id,patient_id,execution_time,duration_minutes,day_index,shift_type
O00101,N001,P001,08:30,15,0,day
O00102,N001,P001,14:30,15,0,day
O00201,N002,P002,16:00,20,0,evening
O00301,N003,P003,00:30,15,1,night"""

    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8-sig") as f:
        f.write(csv_content)
        return f.name


class TestLoadSchedule:
    """测试加载排班数据"""

    def test_load_schedule_from_json(self, sample_schedule_json):
        """测试从JSON加载排班数据"""
        data = load_schedule_from_json(sample_schedule_json)
        assert "schedule" in data
        assert len(data["schedule"]) == 4
        assert data["schedule"][0]["order_id"] == "O00101"

        # 清理
        Path(sample_schedule_json).unlink()

    def test_load_schedule_from_csv(self, sample_schedule_csv):
        """测试从CSV加载排班数据"""
        schedule = load_schedule_from_csv(sample_schedule_csv)
        assert len(schedule) == 4
        assert schedule[0]["order_id"] == "O00101"

        # 清理
        Path(sample_schedule_csv).unlink()


class TestFilterSchedule:
    """测试排班数据过滤"""

    def test_filter_by_nurse(self, sample_schedule_json):
        """测试按护士ID过滤"""
        data = load_schedule_from_json(sample_schedule_json)
        schedule = data["schedule"]

        filtered = filter_schedule(schedule, nurse_id="N001")
        assert len(filtered) == 2
        assert all(s["nurse_id"] == "N001" for s in filtered)

        # 清理
        Path(sample_schedule_json).unlink()

    def test_filter_by_day(self, sample_schedule_json):
        """测试按天索引过滤"""
        data = load_schedule_from_json(sample_schedule_json)
        schedule = data["schedule"]

        filtered = filter_schedule(schedule, day_index=0)
        assert len(filtered) == 3
        assert all(s["day_index"] == 0 for s in filtered)

        # 清理
        Path(sample_schedule_json).unlink()

    def test_filter_by_shift(self, sample_schedule_json):
        """测试按班次类型过滤"""
        data = load_schedule_from_json(sample_schedule_json)
        schedule = data["schedule"]

        filtered = filter_schedule(schedule, shift_type="night")
        assert len(filtered) == 1
        assert filtered[0]["shift_type"] == "night"

        # 清理
        Path(sample_schedule_json).unlink()


class TestSortSchedule:
    """测试排班数据排序"""

    def test_sort_by_time(self, sample_schedule_json):
        """测试按时间排序"""
        data = load_schedule_from_json(sample_schedule_json)
        schedule = data["schedule"]

        sorted_schedule = sort_schedule(schedule, sort_by="time")
        # 按时间排序，先按day_index排序，再按时间排序
        # day 0 items come before day 1 items
        # Within day 0: 08:30 comes before 14:30 comes before 16:00
        assert sorted_schedule[0]["execution_time"] == "08:30"
        assert sorted_schedule[0]["day_index"] == 0
        assert sorted_schedule[1]["execution_time"] == "14:30"
        assert sorted_schedule[2]["execution_time"] == "16:00"
        # day 1 item comes last
        assert sorted_schedule[-1]["day_index"] == 1

        # 清理
        Path(sample_schedule_json).unlink()

    def test_sort_by_nurse(self, sample_schedule_json):
        """测试按护士排序"""
        data = load_schedule_from_json(sample_schedule_json)
        schedule = data["schedule"]

        sorted_schedule = sort_schedule(schedule, sort_by="nurse")
        assert sorted_schedule[0]["nurse_id"] == "N001"
        assert sorted_schedule[-1]["nurse_id"] == "N003"

        # 清理
        Path(sample_schedule_json).unlink()


class TestDisplayTable:
    """测试表格显示"""

    def test_display_schedule_table(self, sample_schedule_json):
        """测试生成排班表格"""
        data = load_schedule_from_json(sample_schedule_json)
        schedule = data["schedule"]
        nurses_map = {n["id"]: n for n in data.get("nurses", [])}
        orders_map = {o["id"]: o for o in data.get("orders", [])}

        table = display_schedule_table(
            schedule,
            nurses_map=nurses_map,
            orders_map=orders_map,
            sort_by="time",
            limit=10,
        )
        assert table is not None
        assert len(table.columns) == 9  # 序号、日期、时间、班次、护士、患者、医嘱、药品、时长

        # 清理
        Path(sample_schedule_json).unlink()

    def test_display_nurse_summary(self, sample_schedule_json):
        """测试生成护士汇总表"""
        data = load_schedule_from_json(sample_schedule_json)
        schedule = data["schedule"]
        nurses_map = {n["id"]: n for n in data.get("nurses", [])}

        table = display_nurse_summary(schedule, nurses_map=nurses_map)
        assert table is not None

        # 清理
        Path(sample_schedule_json).unlink()


class TestShowScheduleCommand:
    """测试show-schedule命令"""

    def test_show_schedule_json(self, sample_schedule_json):
        """测试显示JSON排班"""
        runner = CliRunner()
        result = runner.invoke(cli, ["show-schedule", "-s", sample_schedule_json])
        assert result.exit_code == 0

        # 清理
        Path(sample_schedule_json).unlink()

    def test_show_schedule_with_summary(self, sample_schedule_json):
        """测试显示带汇总的排班"""
        runner = CliRunner()
        result = runner.invoke(cli, ["show-schedule", "-s", sample_schedule_json, "--summary"])
        assert result.exit_code == 0

        # 清理
        Path(sample_schedule_json).unlink()

    def test_show_schedule_with_timeline(self, sample_schedule_json):
        """测试显示带时间线的排班"""
        runner = CliRunner()
        result = runner.invoke(cli, ["show-schedule", "-s", sample_schedule_json, "--timeline", "--timeline-day", "0"])
        assert result.exit_code == 0

        # 清理
        Path(sample_schedule_json).unlink()

    def test_show_schedule_filter_nurse(self, sample_schedule_json):
        """测试按护士筛选排班"""
        runner = CliRunner()
        result = runner.invoke(cli, ["show-schedule", "-s", sample_schedule_json, "-n", "N001"])
        assert result.exit_code == 0

        # 清理
        Path(sample_schedule_json).unlink()

    def test_show_schedule_filter_day(self, sample_schedule_json):
        """测试按天筛选排班"""
        runner = CliRunner()
        result = runner.invoke(cli, ["show-schedule", "-s", sample_schedule_json, "-D", "0"])
        assert result.exit_code == 0

        # 清理
        Path(sample_schedule_json).unlink()

    def test_show_schedule_sort_by_nurse(self, sample_schedule_json):
        """测试按护士排序"""
        runner = CliRunner()
        result = runner.invoke(cli, ["show-schedule", "-s", sample_schedule_json, "-b", "nurse"])
        assert result.exit_code == 0

        # 清理
        Path(sample_schedule_json).unlink()

    def test_show_schedule_with_limit(self, sample_schedule_json):
        """测试限制显示行数"""
        runner = CliRunner()
        result = runner.invoke(cli, ["show-schedule", "-s", sample_schedule_json, "-l", "2"])
        assert result.exit_code == 0

        # 清理
        Path(sample_schedule_json).unlink()

    def test_show_schedule_csv(self, sample_schedule_csv):
        """测试显示CSV排班"""
        runner = CliRunner()
        result = runner.invoke(cli, ["show-schedule", "-s", sample_schedule_csv])
        assert result.exit_code == 0

        # 清理
        Path(sample_schedule_csv).unlink()

    def test_show_schedule_nonexistent_file(self):
        """测试不存在的文件"""
        runner = CliRunner()
        result = runner.invoke(cli, ["show-schedule", "-s", "/nonexistent/schedule.json"])
        assert result.exit_code != 0