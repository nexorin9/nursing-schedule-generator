"""Tests for schedule timeline visualization."""

import pytest
from datetime import time
import json
import tempfile
from pathlib import Path

from visual.schedule_timeline import (
    time_to_minutes,
    generate_timeline_html,
    render_nurse_rows,
    add_legend_and_filters,
    SHIFT_COLORS,
    ORDER_TYPE_COLORS,
)


class TestTimeToMinutes:
    """Test time_to_minutes function."""

    def test_time_object(self):
        """测试 time 对象转换"""
        assert time_to_minutes(time(8, 30)) == 8 * 60 + 30  # 510

    def test_time_string(self):
        """测试时间字符串转换"""
        assert time_to_minutes("08:30") == 8 * 60 + 30  # 510

    def test_midnight(self):
        """测试午夜"""
        assert time_to_minutes(time(0, 0)) == 0
        assert time_to_minutes("00:00") == 0

    def test_end_of_day(self):
        """测试一天结束"""
        assert time_to_minutes(time(23, 59)) == 23 * 60 + 59  # 1439


class TestGenerateTimelineHtml:
    """Test generate_timeline_html function."""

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
                    "execution_time": "09:00",
                    "duration_minutes": 15,
                },
            ],
            "nurses": [
                {"id": "N001", "name": "王明", "station_name": "内科一病区"},
                {"id": "N002", "name": "李丽", "station_name": "内科一病区"},
            ],
            "orders": [
                {
                    "id": "O001",
                    "patient_id": "P001",
                    "patient_name": "患者A",
                    "drug_name": "头孢克肟",
                    "interval_hours": 8,
                },
                {
                    "id": "O002",
                    "patient_id": "P001",
                    "patient_name": "患者A",
                    "drug_name": "氨溴索",
                    "interval_hours": 6,
                },
                {
                    "id": "O003",
                    "patient_id": "P002",
                    "patient_name": "患者B",
                    "drug_name": "奥美拉唑",
                    "interval_hours": 12,
                },
            ],
            "patients": [
                {"id": "P001", "name": "患者A"},
                {"id": "P002", "name": "患者B"},
            ],
            "shifts": [
                {"type": "day", "start_time": "08:00", "end_time": "16:00"},
                {"type": "evening", "start_time": "16:00", "end_time": "24:00"},
                {"type": "night", "start_time": "24:00", "end_time": "08:00"},
            ],
        }

    def test_generate_basic_html(self, sample_schedule):
        """测试生成基本 HTML"""
        html = generate_timeline_html(sample_schedule)

        # 验证基本结构
        assert "<!DOCTYPE html>" in html
        assert "<html lang=" in html
        assert "护理执行时间表" in html

    def test_generate_contains_nurse_names(self, sample_schedule):
        """测试 HTML 包含护士姓名"""
        html = generate_timeline_html(sample_schedule)

        assert "王明" in html
        assert "李丽" in html

    def test_generate_contains_drug_names(self, sample_schedule):
        """测试 HTML 包含药品名称"""
        html = generate_timeline_html(sample_schedule)

        assert "头孢克肟" in html
        assert "氨溴索" in html
        assert "奥美拉唑" in html

    def test_generate_contains_shift_colors(self, sample_schedule):
        """测试 HTML 包含班次颜色"""
        html = generate_timeline_html(sample_schedule)

        # 验证班次颜色被使用
        assert "#4CAF50" in html  # day shift color
        assert "#FF9800" in html  # evening shift color
        assert "#3F51B5" in html  # night shift color

    def test_generate_with_output_file(self, sample_schedule):
        """测试输出到文件"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".html", delete=False
        ) as f:
            output_path = f.name

        try:
            html = generate_timeline_html(sample_schedule, output_path=output_path)
            assert Path(output_path).exists()

            # 读取并验证内容
            content = Path(output_path).read_text(encoding="utf-8")
            assert "王明" in content
        finally:
            Path(output_path).unlink(missing_ok=True)

    def test_generate_empty_slots(self):
        """测试空排班数据"""
        schedule = {
            "slots": [],
            "nurses": [],
            "orders": [],
            "patients": [],
            "shifts": [],
        }
        html = generate_timeline_html(schedule)
        assert "<!DOCTYPE html>" in html

    def test_generate_custom_title(self, sample_schedule):
        """测试自定义标题"""
        html = generate_timeline_html(sample_schedule, title="自定义标题")
        assert "自定义标题" in html

    def test_task_blocks_have_correct_position(self, sample_schedule):
        """测试任务块位置正确"""
        html = generate_timeline_html(sample_schedule)

        # 08:30 = 510 minutes = 510/1440 * 100 = 35.42%
        # 验证有百分比定位
        assert "%" in html
        assert "left:" in html or "left :" in html  # CSS 属性


class TestRenderNurseRows:
    """Test render_nurse_rows function."""

    def test_render_single_nurse(self):
        """测试渲染单个护士"""
        nurses = [{"id": "N001", "name": "王明", "station_name": "内科"}]
        schedule = {
            "slots": [
                {
                    "order_id": "O001",
                    "nurse_id": "N001",
                    "patient_id": "P001",
                    "execution_time": "08:00",
                    "duration_minutes": 15,
                }
            ],
            "orders": [
                {
                    "id": "O001",
                    "patient_id": "P001",
                    "patient_name": "患者A",
                    "drug_name": "头孢",
                    "interval_hours": 8,
                }
            ],
            "shifts": [],
        }

        html = render_nurse_rows(nurses, schedule)
        assert "王明" in html
        assert "内科" in html
        assert "nurse-row" in html

    def test_render_multiple_nurses(self):
        """测试渲染多个护士"""
        nurses = [
            {"id": "N001", "name": "王明", "station_name": "内科"},
            {"id": "N002", "name": "李丽", "station_name": "内科"},
        ]
        schedule = {
            "slots": [],
            "orders": [],
            "shifts": [],
        }

        html = render_nurse_rows(nurses, schedule)
        assert "王明" in html
        assert "李丽" in html


class TestAddLegendAndFilters:
    """Test add_legend_and_filters function."""

    def test_add_legend_with_orders(self):
        """测试添加图例"""
        html = '<div class="timeline-container">'
        orders = [
            {"id": "O001", "interval_hours": 8},
            {"id": "O002", "interval_hours": 6},
        ]

        result = add_legend_and_filters(html, orders)
        assert "Q8H" in result
        assert "Q6H" in result

    def test_add_legend_empty_orders(self):
        """测试空医嘱列表"""
        html = '<div class="timeline-container">'
        result = add_legend_and_filters(html, [])
        assert result == html


class TestShiftColors:
    """Test shift color configuration."""

    def test_shift_colors_defined(self):
        """验证班次颜色已定义"""
        assert "day" in SHIFT_COLORS
        assert "evening" in SHIFT_COLORS
        assert "night" in SHIFT_COLORS

    def test_shift_colors_hex_format(self):
        """验证颜色格式为 HEX"""
        for color in SHIFT_COLORS.values():
            assert color.startswith("#")
            assert len(color) == 7


class TestOrderTypeColors:
    """Test order type color configuration."""

    def test_order_colors_defined(self):
        """验证医嘱类型颜色已定义"""
        expected_types = ["Q4H", "Q6H", "Q8H", "Q12H", "BID", "TID", "QD"]
        for order_type in expected_types:
            assert order_type in ORDER_TYPE_COLORS

    def test_order_colors_hex_format(self):
        """验证颜色格式为 HEX"""
        for color in ORDER_TYPE_COLORS.values():
            assert color.startswith("#")
            assert len(color) == 7


class TestIntegration:
    """Integration tests for timeline visualization."""

    def test_full_workflow(self):
        """测试完整工作流"""
        # 创建模拟数据
        schedule = {
            "slots": [
                {
                    "order_id": f"O{i:03d}",
                    "nurse_id": f"N{(i % 3) + 1:03d}",
                    "patient_id": f"P{(i % 10) + 1:03d}",
                    "execution_time": f"{(8 + i) % 24:02d}:00",
                    "duration_minutes": 15,
                }
                for i in range(20)
            ],
            "nurses": [
                {"id": f"N{i:03d}", "name": f"护士{i}", "station_name": "测试病区"}
                for i in range(1, 4)
            ],
            "orders": [
                {
                    "id": f"O{i:03d}",
                    "patient_id": f"P{(i % 10) + 1:03d}",
                    "patient_name": f"患者{i}",
                    "drug_name": f"药品{i}",
                    "interval_hours": [4, 6, 8, 12][i % 4],
                }
                for i in range(20)
            ],
            "patients": [
                {"id": f"P{i:03d}", "name": f"患者{i}"} for i in range(1, 11)
            ],
            "shifts": [
                {"type": "day", "start_time": "08:00", "end_time": "16:00"},
                {"type": "evening", "start_time": "16:00", "end_time": "24:00"},
                {"type": "night", "start_time": "24:00", "end_time": "08:00"},
            ],
        }

        # 生成 HTML
        html = generate_timeline_html(schedule, title="集成测试时间表")

        # 验证
        assert "集成测试时间表" in html
        assert "护士1" in html
        assert "护士2" in html
        assert "护士3" in html
        assert "task-block" in html
        assert "timeline" in html
