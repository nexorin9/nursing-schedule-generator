"""测试班次配置加载器."""

import pytest
from pathlib import Path
from datetime import time
import tempfile
import os

from data.shift_config import (
    load_shift_config,
    validate_shift_config,
    ShiftConfigError,
    create_default_config,
    save_default_config,
)


class TestValidateShiftConfig:
    """测试 validate_shift_config 函数."""

    def test_valid_8h_config(self):
        """测试有效的8小时三班倒配置."""
        config = {
            "name": "8小时三班倒",
            "shifts": [
                {"type": "day", "start_time": "08:00", "end_time": "16:00"},
                {"type": "evening", "start_time": "16:00", "end_time": "00:00"},
                {"type": "night", "start_time": "00:00", "end_time": "08:00"},
            ],
        }
        # 不应该抛出异常
        validate_shift_config(config)

    def test_valid_12h_config(self):
        """测试有效的12小时两班倒配置."""
        config = {
            "name": "12小时两班倒",
            "shifts": [
                {"type": "day", "start_time": "07:00", "end_time": "19:00"},
                {"type": "night", "start_time": "19:00", "end_time": "07:00"},
            ],
        }
        validate_shift_config(config)

    def test_missing_name(self):
        """测试缺少 name 字段."""
        config = {
            "shifts": [
                {"type": "day", "start_time": "08:00", "end_time": "16:00"},
            ],
        }
        with pytest.raises(ShiftConfigError, match="缺少 'name'"):
            validate_shift_config(config)

    def test_missing_shifts(self):
        """测试缺少 shifts 字段."""
        config = {"name": "测试"}
        with pytest.raises(ShiftConfigError, match="缺少 'shifts'"):
            validate_shift_config(config)

    def test_empty_shifts(self):
        """测试空 shifts 列表."""
        config = {"name": "测试", "shifts": []}
        with pytest.raises(ShiftConfigError, match="必须是非空列表"):
            validate_shift_config(config)

    def test_duplicate_shift_type(self):
        """测试重复的班次类型."""
        config = {
            "name": "测试",
            "shifts": [
                {"type": "day", "start_time": "08:00", "end_time": "16:00"},
                {"type": "day", "start_time": "16:00", "end_time": "00:00"},
            ],
        }
        with pytest.raises(ShiftConfigError, match="班次类型重复"):
            validate_shift_config(config)

    def test_missing_shift_type(self):
        """测试班次缺少 type 字段."""
        config = {
            "name": "测试",
            "shifts": [
                {"start_time": "08:00", "end_time": "16:00"},
            ],
        }
        with pytest.raises(ShiftConfigError, match="缺少 'type'"):
            validate_shift_config(config)

    def test_missing_start_time(self):
        """测试班次缺少 start_time."""
        config = {
            "name": "测试",
            "shifts": [
                {"type": "day", "end_time": "16:00"},
            ],
        }
        with pytest.raises(ShiftConfigError, match="缺少 'start_time'"):
            validate_shift_config(config)

    def test_missing_end_time(self):
        """测试班次缺少 end_time."""
        config = {
            "name": "测试",
            "shifts": [
                {"type": "day", "start_time": "08:00"},
            ],
        }
        with pytest.raises(ShiftConfigError, match="缺少 'end_time'"):
            validate_shift_config(config)

    def test_invalid_time_format(self):
        """测试无效的时间格式."""
        config = {
            "name": "测试",
            "shifts": [
                {"type": "day", "start_time": "8:60", "end_time": "16:00"},  # 分钟超过59
            ],
        }
        with pytest.raises(ShiftConfigError, match="格式无效"):
            validate_shift_config(config)

    def test_invalid_hour(self):
        """测试无效的小时数."""
        config = {
            "name": "测试",
            "shifts": [
                {"type": "day", "start_time": "25:00", "end_time": "16:00"},
            ],
        }
        with pytest.raises(ShiftConfigError, match="格式无效"):
            validate_shift_config(config)

    def test_invalid_minute(self):
        """测试无效的分钟数."""
        config = {
            "name": "测试",
            "shifts": [
                {"type": "day", "start_time": "08:60", "end_time": "16:00"},
            ],
        }
        with pytest.raises(ShiftConfigError, match="格式无效"):
            validate_shift_config(config)

    def test_valid_handover_points(self):
        """测试有效的交接时间点."""
        config = {
            "name": "8小时三班倒",
            "shifts": [
                {"type": "day", "start_time": "08:00", "end_time": "16:00"},
                {"type": "evening", "start_time": "16:00", "end_time": "00:00"},
            ],
            "handover_points": [
                {"time": "16:00", "from_shift": "day", "to_shift": "evening"},
            ],
        }
        validate_shift_config(config)

    def test_duplicate_handover_time(self):
        """测试重复的交接时间点."""
        config = {
            "name": "测试",
            "shifts": [
                {"type": "day", "start_time": "08:00", "end_time": "16:00"},
                {"type": "evening", "start_time": "16:00", "end_time": "00:00"},
            ],
            "handover_points": [
                {"time": "16:00", "from_shift": "day", "to_shift": "evening"},
                {"time": "16:00", "from_shift": "evening", "to_shift": "night"},
            ],
        }
        with pytest.raises(ShiftConfigError, match="交接时间点重复"):
            validate_shift_config(config)


class TestLoadShiftConfig:
    """测试 load_shift_config 函数."""

    def test_load_from_file(self):
        """测试从文件加载配置."""
        config_data = {
            "name": "8小时三班倒",
            "shifts": [
                {"type": "day", "start_time": "08:00", "end_time": "16:00", "handover_time": "16:00"},
                {"type": "evening", "start_time": "16:00", "end_time": "00:00", "handover_time": "00:00"},
                {"type": "night", "start_time": "00:00", "end_time": "08:00", "handover_time": "08:00"},
            ],
            "handover_points": [
                {"time": "16:00", "from_shift": "day", "to_shift": "evening", "description": "白班→小夜班"},
            ],
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            import yaml
            yaml.dump(config_data, f)
            temp_path = f.name

        try:
            schedule = load_shift_config(temp_path)
            assert schedule.name == "8小时三班倒"
            assert len(schedule.shifts) == 3
            assert schedule.shifts[0].type == "day"
            assert schedule.shifts[0].start_time == time(8, 0)
            assert schedule.shifts[0].end_time == time(16, 0)
            assert schedule.shifts[0].handover_time == time(16, 0)
            assert len(schedule.handover_points) == 1
            assert schedule.handover_points[0].time == time(16, 0)
        finally:
            os.unlink(temp_path)

    def test_file_not_found(self):
        """测试文件不存在."""
        with pytest.raises(ShiftConfigError, match="配置文件不存在"):
            load_shift_config("/nonexistent/path/config.yaml")

    def test_empty_config_file(self):
        """测试空配置文件."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("")
            temp_path = f.name

        try:
            with pytest.raises(ShiftConfigError, match="配置文件为空"):
                load_shift_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_invalid_yaml(self):
        """测试无效的 YAML 格式."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("invalid: yaml: content: [")
            temp_path = f.name

        try:
            with pytest.raises(ShiftConfigError, match="YAML 解析错误"):
                load_shift_config(temp_path)
        finally:
            os.unlink(temp_path)


class TestCreateDefaultConfig:
    """测试 create_default_config 函数."""

    def test_create_8h_config(self):
        """测试创建8小时配置."""
        config = create_default_config("8h")
        assert config["name"] == "8小时三班倒"
        assert len(config["shifts"]) == 3
        assert config["shifts"][0]["type"] == "day"
        assert config["shifts"][0]["start_time"] == "08:00"
        assert config["shifts"][0]["end_time"] == "16:00"

    def test_create_12h_config(self):
        """测试创建12小时配置."""
        config = create_default_config("12h")
        assert config["name"] == "12小时两班倒"
        assert len(config["shifts"]) == 2
        assert config["shifts"][0]["type"] == "day"
        assert config["shifts"][0]["start_time"] == "07:00"
        assert config["shifts"][0]["end_time"] == "19:00"

    def test_unsupported_shift_type(self):
        """测试不支持的班次类型."""
        with pytest.raises(ValueError, match="不支持的班次类型"):
            create_default_config("6h")


class TestSaveDefaultConfig:
    """测试 save_default_config 函数."""

    def test_save_and_load(self):
        """测试保存和加载默认配置."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "shift_config.yaml"

            # 保存配置
            save_default_config(config_path, "8h")
            assert config_path.exists()

            # 加载并验证
            schedule = load_shift_config(config_path)
            assert schedule.name == "8小时三班倒"
            assert len(schedule.shifts) == 3

    def test_save_12h_config(self):
        """测试保存12小时配置."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "12h_config.yaml"

            save_default_config(config_path, "12h")
            schedule = load_shift_config(config_path)

            assert schedule.name == "12小时两班倒"
            assert len(schedule.shifts) == 2
            assert schedule.shifts[0].start_time == time(7, 0)
            assert schedule.shifts[0].end_time == time(19, 0)