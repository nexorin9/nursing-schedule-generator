"""Tests for workload heatmap visualization."""

import pytest
from visual.workload_heatmap import (
    generate_heatmap_data,
    render_heatmap_html,
    _build_shift_mapping,
    _time_to_minutes,
    _get_shift_type,
    _get_heat_color,
    _get_shift_color,
    generate_and_save,
)


class TestTimeToMinutes:
    """Test _time_to_minutes function."""

    def test_time_string(self):
        """测试时间字符串转换"""
        assert _time_to_minutes("08:30") == 8 * 60 + 30  # 510

    def test_time_object(self):
        """测试 time 对象转换"""
        from datetime import time
        assert _time_to_minutes(time(14, 0)) == 14 * 60  # 840

    def test_midnight(self):
        """测试午夜"""
        assert _time_to_minutes("00:00") == 0

    def test_end_of_day(self):
        """测试一天结束"""
        assert _time_to_minutes("23:59") == 23 * 60 + 59  # 1439


class TestBuildShiftMapping:
    """Test _build_shift_mapping function."""

    def test_day_shift(self):
        """测试日班映射"""
        shifts = [{"type": "day", "start_time": "08:00", "end_time": "16:00"}]
        mapping = _build_shift_mapping(shifts)
        assert mapping[8 * 60] == "day"  # 08:00
        assert mapping[12 * 60] == "day"  # 12:00
        assert mapping[15 * 60 + 59] == "day"  # 15:59

    def test_night_shift_cross_midnight(self):
        """测试跨午夜的大夜班 (24:00 解析为 00:00)"""
        # 在护理排班中，24:00 作为开始时间表示 00:00 (新一天的开始)
        shifts = [{"type": "night", "start_time": "24:00", "end_time": "08:00"}]
        mapping = _build_shift_mapping(shifts)
        # night 覆盖 00:00-08:00 (即 0-480，但不包括 480)
        assert mapping[0] == "night"  # 00:00 (24:00)
        assert mapping[7 * 60 + 59] == "night"  # 07:59
        assert 480 not in mapping  # 08:00 是边界，不属于 night

    def test_multiple_shifts(self):
        """测试多班次映射"""
        shifts = [
            {"type": "day", "start_time": "08:00", "end_time": "16:00"},
            {"type": "evening", "start_time": "16:00", "end_time": "24:00"},
            {"type": "night", "start_time": "24:00", "end_time": "08:00"},
        ]
        mapping = _build_shift_mapping(shifts)
        # 08:00-15:59 是 day
        assert mapping[8 * 60] == "day"
        assert mapping[15 * 60 + 59] == "day"
        # 16:00-23:59 是 evening
        assert mapping[16 * 60] == "evening"
        assert mapping[23 * 60] == "evening"
        # 00:00-07:59 是 night
        assert mapping[0] == "night"
        assert mapping[7 * 60] == "night"


class TestGetShiftType:
    """Test _get_shift_type function."""

    def test_day_shift(self):
        """测试日班"""
        mapping = {480: "day", 720: "day"}  # 08:00, 12:00
        assert _get_shift_type("08:00", mapping) == "day"
        assert _get_shift_type("12:00", mapping) == "day"

    def test_no_mapping(self):
        """测试无映射时返回 None"""
        mapping = {}
        assert _get_shift_type("08:00", mapping) is None


class TestGetHeatColor:
    """Test _get_heat_color function."""

    def test_low_intensity(self):
        """测试低强度"""
        assert _get_heat_color(0.1) == "#ffebee"
        assert _get_heat_color(0.19) == "#ffebee"

    def test_medium_intensity(self):
        """测试中等强度"""
        assert _get_heat_color(0.4) == "#ef9a9a"
        assert _get_heat_color(0.59) == "#ef9a9a"

    def test_high_intensity(self):
        """测试高强度"""
        assert _get_heat_color(0.9) == "#ef5350"
        assert _get_heat_color(1.0) == "#ef5350"


class TestGetShiftColor:
    """Test _get_shift_color function."""

    def test_day_shift_low(self):
        """测试白班低负载"""
        assert _get_shift_color("day", 1, 10) == "#e8f5e9"

    def test_day_shift_high(self):
        """测试白班高负载"""
        assert _get_shift_color("day", 10, 10) == "#43a047"

    def test_evening_shift(self):
        """测试小夜班颜色"""
        assert _get_shift_color("evening", 5, 10) == "#ffcc80"

    def test_night_shift(self):
        """测试大夜班颜色"""
        assert _get_shift_color("night", 8, 10) == "#64b5f6"

    def test_zero_max(self):
        """测试最大值为零"""
        assert _get_shift_color("day", 0, 0) == "#e0e0e0"


class TestGenerateHeatmapData:
    """Test generate_heatmap_data function."""

    @pytest.fixture
    def sample_schedule(self):
        """创建示例排班数据"""
        return {
            "slots": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "08:30",
                    "duration_minutes": 15,
                },
                {
                    "order_id": "O002",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "14:00",
                    "duration_minutes": 20,
                },
                {
                    "order_id": "O003",
                    "nurse_id": "N002",
                    "patient_id": "P002",
                    "execution_time": "22:00",
                    "duration_minutes": 15,
                },
            ],
            "nurses": [
                {"id": "N001", "name": "王明", "station_id": "S001", "station_name": "内科一病区"},
                {"id": "N002", "name": "李丽", "station_id": "S001", "station_name": "内科一病区"},
            ],
            "shifts": [
                {"type": "day", "start_time": "08:00", "end_time": "16:00"},
                {"type": "evening", "start_time": "16:00", "end_time": "24:00"},
                {"type": "night", "start_time": "24:00", "end_time": "08:00"},
            ],
        }

    def test_basic_generation(self, sample_schedule):
        """测试基本生成"""
        data = generate_heatmap_data(sample_schedule)

        assert "nurse_workload" in data
        assert "average_workload" in data
        assert "max_workload" in data
        assert "min_workload" in data
        assert "station_stats" in data

    def test_nurse_workload_counts(self, sample_schedule):
        """测试护士任务统计"""
        data = generate_heatmap_data(sample_schedule)

        # N001 有 2 个任务 (08:30 day, 14:00 day)
        assert data["nurse_workload"]["N001"]["day"] == 2
        assert data["nurse_workload"]["N001"]["total"] == 2

        # N002 有 1 个任务 (22:00 evening)
        assert data["nurse_workload"]["N002"]["evening"] == 1
        assert data["nurse_workload"]["N002"]["total"] == 1

    def test_workload_stats(self, sample_schedule):
        """测试统计数据"""
        data = generate_heatmap_data(sample_schedule)

        # 平均 = (2 + 1) / 2 = 1.5
        assert data["average_workload"] == 1.5
        # 最大 = 2
        assert data["max_workload"] == 2
        # 最小 = 1
        assert data["min_workload"] == 1

    def test_station_stats(self, sample_schedule):
        """测试病区统计"""
        data = generate_heatmap_data(sample_schedule)

        assert "S001" in data["station_stats"]
        assert data["station_stats"]["S001"]["nurse_count"] == 2
        assert data["station_stats"]["S001"]["total_tasks"] == 3

    def test_empty_slots(self):
        """测试空排班"""
        schedule = {
            "slots": [],
            "nurses": [
                {"id": "N001", "name": "王明", "station_id": "S001", "station_name": "内科一病区"},
            ],
            "shifts": [
                {"type": "day", "start_time": "08:00", "end_time": "16:00"},
            ],
        }
        data = generate_heatmap_data(schedule)

        assert data["nurse_workload"]["N001"]["total"] == 0
        assert data["average_workload"] == 0
        assert data["max_workload"] == 0
        assert data["min_workload"] == 0


class TestRenderHeatmapHtml:
    """Test render_heatmap_html function."""

    def test_html_generation(self):
        """测试 HTML 生成"""
        heatmap_data = {
            "nurse_workload": {
                "N001": {"day": 2, "evening": 1, "night": 0, "total": 3},
                "N002": {"day": 1, "evening": 1, "night": 1, "total": 3},
            },
            "average_workload": 3.0,
            "max_workload": 3,
            "min_workload": 3,
            "station_stats": {
                "S001": {
                    "station_name": "内科一病区",
                    "nurse_count": 2,
                    "total_tasks": 6,
                    "average_tasks": 3.0,
                }
            },
        }

        html = render_heatmap_html(heatmap_data)

        assert "<!DOCTYPE html>" in html
        assert "<html lang=\"zh-CN\">" in html
        assert "护士工作负载热力图" in html
        assert "N001" in html
        assert "N002" in html
        assert "平均任务数" in html

    def test_html_contains_table(self):
        """测试 HTML 包含表格"""
        heatmap_data = {
            "nurse_workload": {"N001": {"day": 0, "evening": 0, "night": 0, "total": 0}},
            "average_workload": 0,
            "max_workload": 0,
            "min_workload": 0,
            "station_stats": {},
        }

        html = render_heatmap_html(heatmap_data)

        assert "<table>" in html
        assert "<thead>" in html
        assert "<tbody>" in html
        assert "白班" in html
        assert "小夜班" in html
        assert "大夜班" in html


class TestGenerateAndSave:
    """Test generate_and_save function."""

    def test_generate_and_save(self, tmp_path):
        """测试生成并保存"""
        schedule_data = {
            "slots": [
                {"order_id": "O001", "nurse_id": "N001", "execution_time": "08:00"},
            ],
            "nurses": [{"id": "N001", "name": "王明"}],
            "shifts": [{"type": "day", "start_time": "08:00", "end_time": "16:00"}],
        }

        output_file = tmp_path / "heatmap.html"
        html = generate_and_save(schedule_data, str(output_file))

        assert output_file.exists()
        assert "<!DOCTYPE html>" in html
        assert html == output_file.read_text(encoding="utf-8")