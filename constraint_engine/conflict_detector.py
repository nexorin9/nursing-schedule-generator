"""冲突检测器 - 检测现有排班的冲突点."""

from dataclasses import dataclass, field
from datetime import time
from typing import Optional

from .interval_constraints import get_interval_violations, get_mutual_exclusion_violations
from .workload_constraints import calculate_workload, calculate_workload_stats


@dataclass
class Conflict:
    """冲突描述"""
    conflict_type: str  # "shift", "interval", "workload", "mutual_exclusion"
    severity: str  # "hard", "soft", "warning"
    description: str
    order_id: Optional[str] = None
    nurse_id: Optional[str] = None
    day_index: Optional[int] = None
    shift_type: Optional[str] = None
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "type": self.conflict_type,
            "severity": self.severity,
            "description": self.description,
            "order_id": self.order_id,
            "nurse_id": self.nurse_id,
            "day_index": self.day_index,
            "shift_type": self.shift_type,
            "details": self.details,
        }


def detect_shift_conflicts(
    schedule: list[dict],
    shifts: list,
    handover_points: list[dict],
    max_tasks_per_shift: int = 8,
) -> list[Conflict]:
    """检测班次相关的冲突。

    检测内容：
    1. 任务跨越交接时间点
    2. 任务超出班次时间范围
    3. 单班次任务数超过上限

    Args:
        schedule: 排班结果列表
        shifts: 班次定义列表
        handover_points: 交接时间点列表，每个元素包含 time, from_shift, to_shift
        max_tasks_per_shift: 单班次最大任务数

    Returns:
        冲突列表
    """
    conflicts = []

    # 构建班次窗口映射
    shift_windows = {}
    for shift in shifts:
        shift_windows[shift.type] = (shift.start_time, shift.handover_time)

    # 构建交接时间点集合
    handover_times = {hp.time for hp in handover_points}

    # 按 (nurse_id, shift_type, day_index) 分组统计任务数
    nurse_shift_tasks: dict[str, dict[tuple, list[dict]]] = {}

    for slot in schedule:
        nurse_id = slot.get("nurse_id")
        shift_type = slot.get("shift_type")
        day_index = slot.get("day_index", 0)
        execution_time = slot.get("execution_time")

        if not nurse_id or not shift_type:
            continue

        key = (nurse_id, shift_type, day_index)
        if key not in nurse_shift_tasks:
            nurse_shift_tasks[key] = []

        task = {
            "slot": slot,
            "execution_time": execution_time,
            "order_id": slot.get("order_id"),
        }
        nurse_shift_tasks[key].append(task)

        # 检查1: 任务时间是否在班次窗口内
        if shift_type in shift_windows:
            start_time, end_time = shift_windows[shift_type]
            exec_time = _parse_time(execution_time)
            if exec_time is not None:
                if not _is_time_in_window(exec_time, start_time, end_time):
                    conflicts.append(Conflict(
                        conflict_type="shift",
                        severity="hard",
                        description=f"护士 {nurse_id} 在第 {day_index} 天 {shift_type} 班的任务 "
                                   f"执行时间 {execution_time} 超出班次范围 ({start_time.strftime('%H:%M')}-{end_time.strftime('%H:%M')})",
                        nurse_id=nurse_id,
                        day_index=day_index,
                        shift_type=shift_type,
                        details={"execution_time": execution_time, "shift_start": str(start_time), "shift_end": str(end_time)},
                    ))

        # 检查2: 任务时间是否落在交接时间点
        if execution_time in handover_times or (exec_time is not None and exec_time in handover_times):
            conflicts.append(Conflict(
                conflict_type="shift",
                severity="hard",
                description=f"护士 {nurse_id} 在第 {day_index} 天 {shift_type} 班的任务 "
                           f"执行时间 {execution_time} 落在交接时间点上",
                nurse_id=nurse_id,
                day_index=day_index,
                shift_type=shift_type,
                details={"execution_time": execution_time},
            ))

    # 检查3: 单班次任务数超过上限
    for (nurse_id, shift_type, day_index), tasks in nurse_shift_tasks.items():
        task_count = len(tasks)
        if task_count > max_tasks_per_shift:
            conflicts.append(Conflict(
                conflict_type="workload",
                severity="hard",
                description=f"护士 {nurse_id} 在第 {day_index} 天 {shift_type} 班有 {task_count} 个任务，"
                           f"超过上限 {max_tasks_per_shift}",
                nurse_id=nurse_id,
                day_index=day_index,
                shift_type=shift_type,
                details={"task_count": task_count, "max_allowed": max_tasks_per_shift},
            ))

    return conflicts


def detect_interval_conflicts(
    schedule: list[dict],
    orders: list,
    allowed_deviation_minutes: int = 15,
) -> list[Conflict]:
    """检测执行间隔冲突。

    Args:
        schedule: 排班结果列表
        orders: 医嘱列表（需包含 id 和 interval_hours 属性）
        allowed_deviation_minutes: 允许的偏差分钟数

    Returns:
        冲突列表
    """
    conflicts = []

    # 构建医嘱间隔映射
    order_intervals = {order.id: order.interval_hours for order in orders}

    # 获取间隔违反列表
    violations = get_interval_violations(schedule, order_intervals, allowed_deviation_minutes)

    for violation in violations:
        conflicts.append(Conflict(
            conflict_type="interval",
            severity="hard",
            description=violation,
            details={"allowed_deviation": allowed_deviation_minutes},
        ))

    return conflicts


def detect_workload_conflicts(
    schedule: list[dict],
    nurses: list,
    max_tasks_per_shift: int = 8,
    max_workload_diff: int = 3,
) -> list[Conflict]:
    """检测工作负载相关冲突。

    Args:
        schedule: 排班结果列表
        nurses: 护士列表
        max_tasks_per_shift: 单班次最大任务数
        max_workload_diff: 同一病区护士间最大允许的工作量差异

    Returns:
        冲突列表
    """
    conflicts = []

    # 按护士分组任务
    nurse_tasks: dict[str, list[dict]] = {}
    for slot in schedule:
        nurse_id = slot.get("nurse_id")
        if nurse_id:
            if nurse_id not in nurse_tasks:
                nurse_tasks[nurse_id] = []
            nurse_tasks[nurse_id].append(slot)

    # 计算每个护士的任务数
    nurse_task_counts = {}
    for nurse_id, tasks in nurse_tasks.items():
        nurse_task_counts[nurse_id] = len(tasks)

    # 检查工作量过载
    for nurse_id, count in nurse_task_counts.items():
        if count > max_tasks_per_shift * 2:  # 连续两班超负荷
            conflicts.append(Conflict(
                conflict_type="workload",
                severity="warning",
                description=f"护士 {nurse_id} 的总任务数 {count} 过高，建议检查排班",
                nurse_id=nurse_id,
                details={"total_tasks": count},
            ))

    # 检查工作量差异
    if len(nurse_task_counts) >= 2:
        counts = list(nurse_task_counts.values())
        max_diff = max(counts) - min(counts)
        if max_diff > max_workload_diff:
            # 找出最忙和最闲的护士
            max_nurse = max(nurse_task_counts.items(), key=lambda x: x[1])[0]
            min_nurse = min(nurse_task_counts.items(), key=lambda x: x[1])[0]
            conflicts.append(Conflict(
                conflict_type="workload",
                severity="soft",
                description=f"护士间工作量差异过大：{max_nurse} ({nurse_task_counts[max_nurse]} 任务) "
                           f"vs {min_nurse} ({nurse_task_counts[min_nurse]} 任务)，差异 {max_diff}",
                nurse_id=max_nurse,
                details={
                    "max_nurse": max_nurse,
                    "min_nurse": min_nurse,
                    "max_count": nurse_task_counts[max_nurse],
                    "min_count": nurse_task_counts[min_nurse],
                    "diff": max_diff,
                },
            ))

    return conflicts


def detect_mutual_exclusion_conflicts(
    schedule: list[dict],
    exclusive_pairs: Optional[list[tuple[str, str]]] = None,
) -> list[Conflict]:
    """检测互斥约束冲突。

    Args:
        schedule: 排班结果列表
        exclusive_pairs: 互斥医嘱对列表，如 [("order1", "order2"), ...]

    Returns:
        冲突列表
    """
    conflicts = []

    if not exclusive_pairs:
        return conflicts

    # 获取互斥违反列表
    violations = get_mutual_exclusion_violations(schedule, exclusive_pairs)

    for violation in violations:
        conflicts.append(Conflict(
            conflict_type="mutual_exclusion",
            severity="hard",
            description=violation,
            details={},
        ))

    return conflicts


def detect_all_conflicts(
    schedule: list[dict],
    shifts: list,
    handover_points: list[dict],
    orders: list,
    nurses: list,
    exclusive_pairs: Optional[list[tuple[str, str]]] = None,
    max_tasks_per_shift: int = 8,
    allowed_deviation_minutes: int = 15,
) -> list[Conflict]:
    """检测所有类型的冲突。

    Args:
        schedule: 排班结果列表
        shifts: 班次定义列表
        handover_points: 交接时间点列表
        orders: 医嘱列表
        nurses: 护士列表
        exclusive_pairs: 互斥医嘱对列表
        max_tasks_per_shift: 单班次最大任务数
        allowed_deviation_minutes: 允许的间隔偏差分钟数

    Returns:
        所有冲突的合并列表
    """
    all_conflicts = []

    # 班次冲突
    shift_conflicts = detect_shift_conflicts(schedule, shifts, handover_points, max_tasks_per_shift)
    all_conflicts.extend(shift_conflicts)

    # 间隔冲突
    interval_conflicts = detect_interval_conflicts(schedule, orders, allowed_deviation_minutes)
    all_conflicts.extend(interval_conflicts)

    # 工作负载冲突
    workload_conflicts = detect_workload_conflicts(schedule, nurses, max_tasks_per_shift)
    all_conflicts.extend(workload_conflicts)

    # 互斥冲突
    mutual_conflicts = detect_mutual_exclusion_conflicts(schedule, exclusive_pairs)
    all_conflicts.extend(mutual_conflicts)

    return all_conflicts


def generate_conflict_summary(conflicts: list[Conflict]) -> str:
    """生成冲突摘要报告。

    Args:
        conflicts: 冲突列表

    Returns:
        格式化的冲突摘要字符串
    """
    if not conflicts:
        return "✓ 未检测到冲突"

    lines = [f"检测到 {len(conflicts)} 个冲突", "=" * 50]

    # 按类型分组
    by_type: dict[str, list[Conflict]] = {}
    for conflict in conflicts:
        if conflict.conflict_type not in by_type:
            by_type[conflict.conflict_type] = []
        by_type[conflict.conflict_type].append(conflict)

    # 按严重程度排序
    severity_order = {"hard": 0, "soft": 1, "warning": 2}

    for conflict_type, type_conflicts in by_type.items():
        type_conflicts.sort(key=lambda c: severity_order.get(c.severity, 99))
        lines.append(f"\n【{_conflict_type_name(conflict_type)}】({len(type_conflicts)} 项)")

        for conflict in type_conflicts:
            severity_marker = _severity_marker(conflict.severity)
            lines.append(f"  {severity_marker} {conflict.description}")

    # 统计
    hard_count = sum(1 for c in conflicts if c.severity == "hard")
    soft_count = sum(1 for c in conflicts if c.severity == "soft")
    warning_count = sum(1 for c in conflicts if c.severity == "warning")

    lines.append("\n" + "-" * 50)
    lines.append(f"总计: {hard_count} 硬约束违反, {soft_count} 软约束违反, {warning_count} 警告")

    return "\n".join(lines)


def _parse_time(time_str) -> Optional[time]:
    """解析时间字符串为 time 对象."""
    if time_str is None:
        return None
    if isinstance(time_str, time):
        return time_str
    try:
        parts = time_str.split(":")
        return time(int(parts[0]), int(parts[1]))
    except (ValueError, AttributeError, IndexError):
        return None


def _is_time_in_window(t: time, start: time, end: time) -> bool:
    """检查时间是否在窗口内（不含end）."""
    start_min = start.hour * 60 + start.minute
    end_min = end.hour * 60 + end.minute
    t_min = t.hour * 60 + t.minute

    if end_min < start_min:
        # 跨越午夜，如 00:00-08:00
        return t_min >= start_min or t_min < end_min
    else:
        return start_min <= t_min < end_min


def _conflict_type_name(conflict_type: str) -> str:
    """获取冲突类型的中文名称."""
    names = {
        "shift": "班次冲突",
        "interval": "间隔冲突",
        "workload": "工作量冲突",
        "mutual_exclusion": "互斥冲突",
    }
    return names.get(conflict_type, conflict_type)


def _severity_marker(severity: str) -> str:
    """获取严重程度标记."""
    markers = {
        "hard": "✗",
        "soft": "⚠",
        "warning": "⚐",
    }
    return markers.get(severity, "?")
