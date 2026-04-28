"""Data models for nursing schedule generator."""

from dataclasses import dataclass, field
from datetime import time, timedelta
from typing import Optional


@dataclass
class Nurse:
    """护士模型"""
    id: str
    name: str
    station_id: str
    shift_type: str  # "day", "evening", "night", or "mixed"
    preferences: Optional[dict] = None

    def __hash__(self):
        return hash(self.id)


@dataclass
class Shift:
    """班次模型"""
    type: str  # "day", "evening", "night"
    start_time: time
    end_time: time
    handover_time: time  # 交接时间点

    def get_duration_hours(self) -> float:
        """计算班次时长（小时）"""
        start_minutes = self.start_time.hour * 60 + self.start_time.minute
        end_minutes = self.end_time.hour * 60 + self.end_time.minute

        if end_minutes < start_minutes:
            # 跨越午夜
            end_minutes += 24 * 60

        return (end_minutes - start_minutes) / 60

    def is_time_in_shift(self, t: time) -> bool:
        """检查时间是否在班次内（不含交接点）

        交接时间点属于下一班次，不属于当前班次。
        例如 08:00-16:00 班次的交接点 16:00 属于 16:00-24:00 班次。
        """
        t_minutes = t.hour * 60 + t.minute

        if self.start_time > self.handover_time:
            # 跨越午夜的班次（如夜班 00:00-08:00）
            start_minutes = self.start_time.hour * 60 + self.start_time.minute
            handover_minutes = self.handover_time.hour * 60 + self.handover_time.minute
            # 包含开始时间（属于本班次），不包含交接时间点（属于下一班次）
            return t_minutes >= start_minutes or t_minutes < handover_minutes
        else:
            start_minutes = self.start_time.hour * 60 + self.start_time.minute
            end_minutes = self.handover_time.hour * 60 + self.handover_time.minute
            # 包含开始时间，不包含交接时间点
            return start_minutes <= t_minutes < end_minutes


@dataclass
class NursingStation:
    """病区模型"""
    id: str
    name: str
    bed_count: int
    nurses: list[Nurse] = field(default_factory=list)

    def add_nurse(self, nurse: Nurse):
        """添加护士到病区"""
        if nurse.station_id == self.id:
            self.nurses.append(nurse)

    def get_nurse_by_id(self, nurse_id: str) -> Optional[Nurse]:
        """根据ID获取护士"""
        for nurse in self.nurses:
            if nurse.id == nurse_id:
                return nurse
        return None


@dataclass
class LongTermOrder:
    """长期医嘱模型"""
    id: str
    patient_id: str
    patient_name: str
    drug_name: str
    dosage: str
    unit: str
    interval_hours: float  # 执行间隔小时数，如 4, 6, 8, 12 等
    preferred_window_start: time  # 首选执行时间窗开始
    preferred_window_end: time  # 首选执行时间窗结束
    nurse_id: Optional[str] = None  # 指定护士（可选）
    route: str = "口服"  # 用药途径

    def get_interval_timedelta(self) -> timedelta:
        """获取间隔时长"""
        return timedelta(hours=self.interval_hours)

    def get_allowed_deviation_minutes(self) -> int:
        """允许的偏差分钟数（±15分钟）"""
        return 15

    def is_execution_time_valid(self, exec_time: time) -> bool:
        """检查执行时间是否在首选时间窗内"""
        exec_minutes = exec_time.hour * 60 + exec_time.minute
        start_minutes = self.preferred_window_start.hour * 60 + self.preferred_window_start.minute
        end_minutes = self.preferred_window_end.hour * 60 + self.preferred_window_end.minute

        if start_minutes <= end_minutes:
            return start_minutes <= exec_minutes <= end_minutes
        else:
            # 跨越午夜的时间窗
            return exec_minutes >= start_minutes or exec_minutes <= end_minutes


# 常用医嘱间隔类型定义
ORDER_INTERVAL_TYPES = {
    "Q4H": 4,
    "Q6H": 6,
    "Q8H": 8,
    "Q12H": 12,
    "BID": 2,
    "TID": 3,
    "QD": 1,
}


@dataclass
class ExecutionSlot:
    """执行时间槽（用于排班结果）"""
    order_id: str
    nurse_id: str
    patient_id: str
    execution_time: time
    duration_minutes: int = 15  # 默认执行时长15分钟

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "nurse_id": self.nurse_id,
            "patient_id": self.patient_id,
            "execution_time": self.execution_time.strftime("%H:%M"),
            "duration_minutes": self.duration_minutes,
        }