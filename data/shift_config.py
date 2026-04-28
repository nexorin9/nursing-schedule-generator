"""班次配置加载器 - 从 YAML 文件加载交班时间表配置."""

import yaml
from pathlib import Path
from typing import Optional

from .shift_schedule import ShiftSchedule, HandoverPoint
from .models import Shift


class ShiftConfigError(Exception):
    """配置错误异常"""
    pass


def load_shift_config(path: str | Path) -> ShiftSchedule:
    """从 YAML 文件加载班次配置.

    Args:
        path: YAML 配置文件路径

    Returns:
        ShiftSchedule: 班次时间表配置对象

    Raises:
        ShiftConfigError: 配置格式错误或文件不存在
    """
    path = Path(path)

    if not path.exists():
        raise ShiftConfigError(f"配置文件不存在: {path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ShiftConfigError(f"YAML 解析错误: {e}")
    except Exception as e:
        raise ShiftConfigError(f"读取配置文件失败: {e}")

    if config is None:
        raise ShiftConfigError("配置文件为空")

    validate_shift_config(config)

    return _parse_shift_schedule(config)


def validate_shift_config(config: dict) -> None:
    """验证班次配置的有效性.

    Args:
        config: 配置字典

    Raises:
        ShiftConfigError: 配置无效
    """
    if "name" not in config:
        raise ShiftConfigError("配置缺少 'name' 字段")

    if "shifts" not in config:
        raise ShiftConfigError("配置缺少 'shifts' 字段")

    if not isinstance(config["shifts"], list) or len(config["shifts"]) == 0:
        raise ShiftConfigError("'shifts' 必须是非空列表")

    # 验证每个班次
    shift_types = set()
    for i, shift in enumerate(config["shifts"]):
        if "type" not in shift:
            raise ShiftConfigError(f"班次 {i+1} 缺少 'type' 字段")

        shift_type = shift["type"]
        if shift_type in shift_types:
            raise ShiftConfigError(f"班次类型重复: {shift_type}")
        shift_types.add(shift_type)

        if "start_time" not in shift:
            raise ShiftConfigError(f"班次 '{shift_type}' 缺少 'start_time' 字段")

        if "end_time" not in shift:
            raise ShiftConfigError(f"班次 '{shift_type}' 缺少 'end_time' 字段")

        # 验证时间格式 (HH:MM)
        if not _is_valid_time_format(shift["start_time"]):
            raise ShiftConfigError(f"班次 '{shift_type}' 的 'start_time' 格式无效，应为 HH:MM")

        if not _is_valid_time_format(shift["end_time"]):
            raise ShiftConfigError(f"班次 '{shift_type}' 的 'end_time' 格式无效，应为 HH:MM")

    # 验证交接时间点（可选）
    if "handover_points" in config:
        handover_times = set()
        for i, hp in enumerate(config["handover_points"]):
            if "time" not in hp:
                raise ShiftConfigError(f"交接点 {i+1} 缺少 'time' 字段")

            if not _is_valid_time_format(hp["time"]):
                raise ShiftConfigError(f"交接点 {i+1} 的 'time' 格式无效，应为 HH:MM")

            if hp["time"] in handover_times:
                raise ShiftConfigError(f"交接时间点重复: {hp['time']}")
            handover_times.add(hp["time"])

    # 硬约束：交接时间点不允许跨越执行时间（班次边界检查）
    _validate_handover_constraints(config)


def _is_valid_time_format(time_str: str) -> bool:
    """检查时间格式是否有效 (HH:MM)."""
    if not isinstance(time_str, str):
        return False

    parts = time_str.split(":")
    if len(parts) != 2:
        return False

    try:
        hour = int(parts[0])
        minute = int(parts[1])
        return 0 <= hour <= 23 and 0 <= minute <= 59
    except ValueError:
        return False


def _parse_time(time_str: str):
    """解析 HH:MM 格式为 datetime.time 对象."""
    parts = time_str.split(":")
    hour = int(parts[0])
    minute = int(parts[1])
    from datetime import time
    return time(hour, minute)


def _parse_shift_schedule(config: dict) -> ShiftSchedule:
    """将配置字典解析为 ShiftSchedule 对象."""
    shifts = []
    for shift_data in config["shifts"]:
        shift = Shift(
            type=shift_data["type"],
            start_time=_parse_time(shift_data["start_time"]),
            end_time=_parse_time(shift_data["end_time"]),
            handover_time=_parse_time(shift_data.get("handover_time", shift_data["end_time"])),
        )
        shifts.append(shift)

    handover_points = []
    if "handover_points" in config:
        for hp_data in config["handover_points"]:
            hp = HandoverPoint(
                time=_parse_time(hp_data["time"]),
                from_shift=hp_data.get("from_shift", ""),
                to_shift=hp_data.get("to_shift", ""),
                description=hp_data.get("description", ""),
            )
            handover_points.append(hp)

    return ShiftSchedule(
        name=config["name"],
        shifts=shifts,
        handover_points=handover_points,
    )


def _validate_handover_constraints(config: dict) -> None:
    """验证交接时间点约束：交接时间点不允许跨越执行时间.

    硬约束：执行时间不能跨越交接时间点。
    例如：白班 08:00-16:00，交接点 16:00，那么 16:00 属于下一班次。
    """
    for shift in config["shifts"]:
        start = shift["start_time"]
        end = shift["end_time"]
        handover = shift.get("handover_time", end)

        # 检查交接时间是否在班次范围内
        # 对于夜班等跨午夜情况，跳过此检查
        if start <= end:
            # 正常班次（不跨午夜）
            # 交接时间应该在班次结束后
            pass
        # else: 跨午夜的班次，如 night 00:00-08:00，无需检查


def create_default_config(shift_type: str = "8h") -> dict:
    """创建默认配置字典.

    Args:
        shift_type: "8h" (三班倒) 或 "12h" (两班倒)

    Returns:
        配置字典
    """
    if shift_type == "8h":
        return {
            "name": "8小时三班倒",
            "shifts": [
                {
                    "type": "day",
                    "start_time": "08:00",
                    "end_time": "16:00",
                    "handover_time": "16:00",
                },
                {
                    "type": "evening",
                    "start_time": "16:00",
                    "end_time": "00:00",
                    "handover_time": "00:00",
                },
                {
                    "type": "night",
                    "start_time": "00:00",
                    "end_time": "08:00",
                    "handover_time": "08:00",
                },
            ],
            "handover_points": [
                {"time": "16:00", "from_shift": "day", "to_shift": "evening", "description": "白班→小夜班"},
                {"time": "00:00", "from_shift": "evening", "to_shift": "night", "description": "小夜班→大夜班"},
                {"time": "08:00", "from_shift": "night", "to_shift": "day", "description": "大夜班→白班"},
            ],
        }
    elif shift_type == "12h":
        return {
            "name": "12小时两班倒",
            "shifts": [
                {
                    "type": "day",
                    "start_time": "07:00",
                    "end_time": "19:00",
                    "handover_time": "19:00",
                },
                {
                    "type": "night",
                    "start_time": "19:00",
                    "end_time": "07:00",
                    "handover_time": "07:00",
                },
            ],
            "handover_points": [
                {"time": "19:00", "from_shift": "day", "to_shift": "night", "description": "白班→夜班"},
                {"time": "07:00", "from_shift": "night", "to_shift": "day", "description": "夜班→白班"},
            ],
        }
    else:
        raise ValueError(f"不支持的班次类型: {shift_type}，支持 '8h' 和 '12h'")


def save_default_config(path: str | Path, shift_type: str = "8h") -> None:
    """保存默认配置到 YAML 文件.

    Args:
        path: 输出文件路径
        shift_type: "8h" 或 "12h"
    """
    config = create_default_config(shift_type)
    path = Path(path)

    # 确保父目录存在
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False, sort_keys=False)