"""交班时间表配置模型."""

from dataclasses import dataclass, field
from datetime import time
from typing import Optional

from .models import Shift


@dataclass
class HandoverPoint:
    """交接时间点"""
    time: time
    from_shift: str
    to_shift: str
    description: str = ""


@dataclass
class ShiftSchedule:
    """交班时间表配置"""
    name: str
    shifts: list[Shift]
    handover_points: list[HandoverPoint] = field(default_factory=list)

    def get_shift_by_type(self, shift_type: str) -> Optional[Shift]:
        """根据类型获取班次"""
        for shift in self.shifts:
            if shift.type == shift_type:
                return shift
        return None

    def get_shift_at_time(self, t: time) -> Optional[Shift]:
        """获取指定时间所在的班次"""
        for shift in self.shifts:
            if shift.is_time_in_shift(t):
                return shift
        return None

    def get_all_handover_times(self) -> list[time]:
        """获取所有交接时间点"""
        return [hp.time for hp in self.handover_points]

    def get_next_shift(self, current_shift_type: str) -> Optional[Shift]:
        """获取当前班次后的下一个班次"""
        shift_types = ["day", "evening", "night"]
        try:
            current_idx = shift_types.index(current_shift_type)
            next_idx = (current_idx + 1) % len(shift_types)
            return self.get_shift_by_type(shift_types[next_idx])
        except ValueError:
            return None

    @classmethod
    def create_8h_three_shift(cls) -> "ShiftSchedule":
        """创建8小时三班倒配置（08:00-16:00, 16:00-24:00, 24:00-08:00）"""
        shifts = [
            Shift(type="day", start_time=time(8, 0), end_time=time(16, 0), handover_time=time(16, 0)),
            Shift(type="evening", start_time=time(16, 0), end_time=time(0, 0), handover_time=time(0, 0)),  # 24:00 = 00:00
            Shift(type="night", start_time=time(0, 0), end_time=time(8, 0), handover_time=time(8, 0)),
        ]
        handover_points = [
            HandoverPoint(time=time(16, 0), from_shift="day", to_shift="evening", description="白班→小夜班"),
            HandoverPoint(time=time(0, 0), from_shift="evening", to_shift="night", description="小夜班→大夜班"),  # 24:00 = 00:00
            HandoverPoint(time=time(8, 0), from_shift="night", to_shift="day", description="大夜班→白班"),
        ]
        return cls(name="8小时三班倒", shifts=shifts, handover_points=handover_points)

    @classmethod
    def create_12h_two_shift(cls) -> "ShiftSchedule":
        """创建12小时两班倒配置（07:00-19:00, 19:00-07:00）"""
        shifts = [
            Shift(type="day", start_time=time(7, 0), end_time=time(19, 0), handover_time=time(19, 0)),
            Shift(type="night", start_time=time(19, 0), end_time=time(7, 0), handover_time=time(7, 0)),
        ]
        handover_points = [
            HandoverPoint(time=time(19, 0), from_shift="day", to_shift="night", description="白班→夜班"),
            HandoverPoint(time=time(7, 0), from_shift="night", to_shift="day", description="夜班→白班"),
        ]
        return cls(name="12小时两班倒", shifts=shifts, handover_points=handover_points)

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "name": self.name,
            "shifts": [
                {
                    "type": s.type,
                    "start_time": s.start_time.strftime("%H:%M"),
                    "end_time": s.end_time.strftime("%H:%M"),
                    "handover_time": s.handover_time.strftime("%H:%M"),
                }
                for s in self.shifts
            ],
            "handover_points": [
                {
                    "time": hp.time.strftime("%H:%M"),
                    "from_shift": hp.from_shift,
                    "to_shift": hp.to_shift,
                    "description": hp.description,
                }
                for hp in self.handover_points
            ],
        }