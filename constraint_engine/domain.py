"""时间窗口域定义 - 变量的可行时间集合."""

from dataclasses import dataclass
from datetime import time, timedelta


@dataclass
class TimeWindow:
    """时间窗口：包含开始和结束时间."""

    start: time
    end: time

    def contains(self, t: time) -> bool:
        """检查时间是否在窗口内（不含end）"""
        t_minutes = t.hour * 60 + t.minute
        start_minutes = self.start.hour * 60 + self.start.minute
        end_minutes = self.end.hour * 60 + self.end.minute

        if start_minutes <= end_minutes:
            # 正常情况（如 08:00-16:00）
            return start_minutes <= t_minutes < end_minutes
        else:
            # 跨越午夜（如 22:00-06:00）
            return t_minutes >= start_minutes or t_minutes < end_minutes

    def duration_minutes(self) -> int:
        """计算窗口时长（分钟）"""
        start_minutes = self.start.hour * 60 + self.start.minute
        end_minutes = self.end.hour * 60 + self.end.minute
        if end_minutes <= start_minutes:
            end_minutes += 24 * 60
        return end_minutes - start_minutes

    def overlaps(self, other: "TimeWindow") -> bool:
        """检查两个时间窗口是否重叠"""
        # 窗口1: [start1, end1), 窗口2: [start2, end2)
        # 转换为分钟
        def to_minutes(t: time) -> int:
            return t.hour * 60 + t.minute

        s1, e1 = to_minutes(self.start), to_minutes(self.end)
        s2, e2 = to_minutes(other.start), to_minutes(other.end)

        # 处理跨越午夜的情况
        if e1 <= s1:
            e1 += 24 * 60
        if e2 <= s2:
            e2 += 24 * 60

        return not (e1 <= s2 or e2 <= s1)


class TimeWindowDomain:
    """变量的可行时间域.

    表示一个执行变量所有可能的执行时间点的集合。
    基于时间窗口计算生成。
    """

    def __init__(self, windows: list[TimeWindow] | None = None):
        self.windows: list[TimeWindow] = windows or []

    def add_window(self, window: TimeWindow):
        """添加一个可行时间窗口"""
        self.windows.append(window)

    def get_all_times(self, step_minutes: int = 5) -> list[time]:
        """生成所有可行时间点（按指定步长）"""
        times = []
        for window in self.windows:
            times.extend(self._generate_times_in_window(window, step_minutes))
        return sorted(times, key=lambda t: t.hour * 60 + t.minute)

    def _generate_times_in_window(self, window: TimeWindow, step_minutes: int) -> list[time]:
        """在单个窗口内生成时间点"""
        times = []
        start_minutes = window.start.hour * 60 + window.start.minute
        end_minutes = window.end.hour * 60 + window.end.minute

        # 处理跨越午夜
        if end_minutes <= start_minutes:
            end_minutes += 24 * 60

        current = start_minutes
        while current < end_minutes:
            hour = (current // 60) % 24
            minute = current % 60
            times.append(time(hour, minute))
            current += step_minutes

        return times

    def filter_by_exclusion(self, excluded_times: list[time]) -> "TimeWindowDomain":
        """排除指定时间点，返回新的域"""
        excluded_set = set((t.hour * 60 + t.minute) for t in excluded_times)
        new_windows = []
        for window in self.windows:
            new_times = [t for t in self.get_all_times() if t not in excluded_set and window.contains(t)]
            if new_times:
                new_windows.append(window)
        return TimeWindowDomain(new_windows)

    def is_empty(self) -> bool:
        """检查域是否为空"""
        return len(self.windows) == 0

    def __len__(self):
        return sum(w.duration_minutes() // 5 for w in self.windows)

    def __repr__(self):
        return f"TimeWindowDomain(windows={len(self.windows)})"


class DomainFactory:
    """域工厂，从配置和班次信息生成变量域."""

    @staticmethod
    def create_domain_for_order(
        order_preferred_start: time,
        order_preferred_end: time,
        shift_start: time,
        shift_end: time,
        shift_handover: time,
        step_minutes: int = 5,
    ) -> TimeWindowDomain:
        """为单个执行变量创建可行时间域.

        域 = 首选执行时间窗 ∩ 班次时间范围（不含交接点）

        Args:
            order_preferred_start: 医嘱首选执行时间窗开始
            order_preferred_end: 医嘱首选执行时间窗结束
            shift_start: 班次开始时间
            shift_end: 班次结束时间
            shift_handover: 班次交接时间点
            step_minutes: 时间点生成步长（分钟）

        Returns:
            TimeWindowDomain: 可行时间域
        """
        # 计算班次有效时间范围（不含交接点）
        shift_window = TimeWindow(start=shift_start, end=shift_handover)
        order_window = TimeWindow(start=order_preferred_start, end=order_preferred_end)

        # 取交集
        intersection = DomainFactory._intersect_windows(shift_window, order_window)
        return intersection

    @staticmethod
    def _intersect_windows(w1: TimeWindow, w2: TimeWindow) -> TimeWindowDomain:
        """计算两个时间窗口的交集"""
        # 转换为分钟处理
        def to_minutes(t: time) -> int:
            return t.hour * 60 + t.minute

        s1, e1 = to_minutes(w1.start), to_minutes(w1.end)
        s2, e2 = to_minutes(w2.start), to_minutes(w2.end)

        # 处理跨越午夜的窗口
        if e1 <= s1:
            e1 += 24 * 60
        if e2 <= s2:
            e2 += 24 * 60

        # 计算交集
        intersection_start = max(s1, s2)
        intersection_end = min(e1, e2)

        if intersection_start >= intersection_end:
            return TimeWindowDomain()  # 无交集，返回空域

        # 转换回time
        start_hour = (intersection_start // 60) % 24
        start_min = intersection_start % 60
        end_hour = (intersection_end // 60) % 24
        end_min = intersection_end % 60

        result_window = TimeWindow(start=time(start_hour, start_min), end=time(end_hour, end_min))
        return TimeWindowDomain([result_window])

    @staticmethod
    def create_full_shift_domain(shift_start: time, shift_end: time, step_minutes: int = 5) -> TimeWindowDomain:
        """创建覆盖整个班次的域（不含交接点）"""
        return TimeWindowDomain([TimeWindow(start=shift_start, end=shift_end)])

    @staticmethod
    def merge_domains(*domains: TimeWindowDomain) -> TimeWindowDomain:
        """合并多个域（取并集）"""
        all_windows = []
        for domain in domains:
            all_windows.extend(domain.windows)
        return TimeWindowDomain(all_windows)
