"""解决方案验证器 - 对求解结果进行完整验证."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import time
from typing import Optional

from .variables import ExecutionVariable
from .graph import ConstraintGraph, ConstraintType, ConstraintEdge


@dataclass
class ValidationResult:
    """验证结果."""
    is_valid: bool = True  # 是否所有约束都满足（默认为 True）
    hard_constraint_violations: list[str] = field(default_factory=list)  # 硬约束违反列表
    soft_constraint_violations: list[str] = field(default_factory=list)  # 软约束违反列表
    warnings: list[str] = field(default_factory=list)  # 警告信息
    statistics: dict = field(default_factory=dict)  # 统计信息

    def add_hard_violation(self, message: str):
        """添加硬约束违反."""
        self.hard_constraint_violations.append(message)
        self.is_valid = False

    def add_soft_violation(self, message: str):
        """添加软约束违反."""
        self.soft_constraint_violations.append(message)

    def add_warning(self, message: str):
        """添加警告."""
        self.warnings.append(message)

    def summary(self) -> str:
        """生成验证结果摘要."""
        lines = []
        if self.is_valid:
            lines.append("✓ 验证通过：所有硬约束均满足")
        else:
            lines.append("✗ 验证失败：存在硬约束违反")

        if self.hard_constraint_violations:
            lines.append(f"\n硬约束违反 ({len(self.hard_constraint_violations)} 项)：")
            for v in self.hard_constraint_violations:
                lines.append(f"  - {v}")

        if self.soft_constraint_violations:
            lines.append(f"\n软约束违反 ({len(self.soft_constraint_violations)} 项)：")
            for v in self.soft_constraint_violations:
                lines.append(f"  - {v}")

        if self.warnings:
            lines.append(f"\n警告 ({len(self.warnings)} 项)：")
            for w in self.warnings:
                lines.append(f"  - {w}")

        return "\n".join(lines)


def time_to_minutes(t) -> int:
    """将 time 转换为分钟数."""
    if isinstance(t, str):
        h, m = map(int, t.split(":"))
        return h * 60 + m
    elif isinstance(t, time):
        return t.hour * 60 + t.minute
    return t


def validate_solution(
    schedule: list[dict],
    constraint_graph: ConstraintGraph,
    orders: Optional[list] = None,
    nurses: Optional[list] = None,
    shifts: Optional[list] = None,
    max_tasks_per_shift: int = 8,
) -> ValidationResult:
    """验证排班解决方案是否满足所有约束.

    Args:
        schedule: 排班结果列表，每个元素包含 order_id, nurse_id, execution_time 等
        constraint_graph: 约束图
        orders: 医嘱列表（用于获取间隔信息）
        nurses: 护士列表（用于验证护士存在性）
        shifts: 班次列表（用于验证班次边界）
        max_tasks_per_shift: 单班次最大任务数

    Returns:
        ValidationResult: 验证结果
    """
    result = ValidationResult(is_valid=True)

    if not schedule:
        result.add_hard_violation("排班结果为空")
        return result

    # 构建查询索引
    # execution_time -> [schedule_items]
    time_index: dict[int, list[dict]] = {}
    # (nurse_id, day_index, shift_type) -> [schedule_items]
    nurse_shift_index: dict[tuple, list[dict]] = {}
    # order_id -> [schedule_items]
    order_index: dict[str, list[dict]] = {}

    for item in schedule:
        exec_time = item.get("execution_time")
        if exec_time:
            exec_minutes = time_to_minutes(exec_time)
            if exec_minutes not in time_index:
                time_index[exec_minutes] = []
            time_index[exec_minutes].append(item)

        nurse_id = item.get("nurse_id")
        day_index = item.get("day_index", 0)
        shift_type = item.get("shift_type", "")

        if nurse_id:
            key = (nurse_id, day_index, shift_type)
            if key not in nurse_shift_index:
                nurse_shift_index[key] = []
            nurse_shift_index[key].append(item)

        order_id = item.get("order_id")
        if order_id:
            if order_id not in order_index:
                order_index[order_id] = []
            order_index[order_id].append(item)

    # 1. 验证班次边界约束
    if shifts:
        for shift in shifts:
            shift_start = time_to_minutes(shift.start_time)
            shift_end = time_to_minutes(shift.handover_time)

            for item in schedule:
                if item.get("shift_type") != shift.type:
                    continue
                exec_minutes = time_to_minutes(item.get("execution_time", ""))
                if exec_minutes < shift_start or exec_minutes >= shift_end:
                    result.add_hard_violation(
                        f"医嘱 {item.get('order_id')} 在 {item.get('execution_time')} "
                        f"超出班次 {shift.type} 范围 ({shift.start_time}-{shift.handover_time})"
                    )

    # 2. 验证同一护士同一时刻不同时执行多个任务（±15分钟窗口内）
    # 按护士分组所有任务
    all_nurse_tasks: dict[str, list[dict]] = {}
    for item in schedule:
        nurse_id = item.get("nurse_id")
        if nurse_id:
            if nurse_id not in all_nurse_tasks:
                all_nurse_tasks[nurse_id] = []
            all_nurse_tasks[nurse_id].append(item)

    # 检查同一护士的多个任务是否在30分钟窗口内重叠
    for nurse_id, nurse_task_list in all_nurse_tasks.items():
        if len(nurse_task_list) <= 1:
            continue
        # 按执行时间排序
        sorted_items = sorted(nurse_task_list, key=lambda x: time_to_minutes(x.get("execution_time", "")))
        for i in range(len(sorted_items) - 1):
            t1 = time_to_minutes(sorted_items[i].get("execution_time", ""))
            t2 = time_to_minutes(sorted_items[i + 1].get("execution_time", ""))
            if abs(t2 - t1) < 30:  # 30分钟最小间隔
                result.add_hard_violation(
                    f"护士 {nurse_id} 在 {sorted_items[i].get('execution_time')} 和 "
                    f"{sorted_items[i+1].get('execution_time')} 同时执行多个任务"
                )

    # 3. 验证执行间隔约束
    if orders:
        order_intervals = {order.id: order.interval_hours for order in orders if hasattr(order, 'interval_hours')}

        for order_id, items in order_index.items():
            interval_hours = order_intervals.get(order_id, 8.0)
            min_interval_minutes = interval_hours * 60 - 15  # 允许±15分钟偏差

            # 按天分组验证
            items_by_day: dict[int, list[dict]] = {}
            for item in items:
                day = item.get("day_index", 0)
                if day not in items_by_day:
                    items_by_day[day] = []
                items_by_day[day].append(item)

            for day, day_items in items_by_day.items():
                sorted_items = sorted(day_items, key=lambda x: time_to_minutes(x.get("execution_time", "")))
                for i in range(len(sorted_items) - 1):
                    t1 = time_to_minutes(sorted_items[i].get("execution_time", ""))
                    t2 = time_to_minutes(sorted_items[i + 1].get("execution_time", ""))
                    diff = t2 - t1
                    if diff < min_interval_minutes:
                        result.add_hard_violation(
                            f"医嘱 {order_id} 在第 {day} 天 {sorted_items[i].get('execution_time')} 和 "
                            f"{sorted_items[i+1].get('execution_time')} 间隔 {diff} 分钟，"
                            f"小于要求的 {min_interval_minutes} 分钟"
                        )

    # 4. 验证单班次最大任务数
    for (nurse_id, day_index, shift_type), items in nurse_shift_index.items():
        if len(items) > max_tasks_per_shift:
            result.add_hard_violation(
                f"护士 {nurse_id} 在第 {day_index} 天 {shift_type} 班次有 {len(items)} 个任务，"
                f"超过上限 {max_tasks_per_shift}"
            )

    # 5. 验证约束图中标记的硬约束
    hard_constraints = constraint_graph.get_hard_constraints()
    for edge in hard_constraints:
        if edge.constraint_type == ConstraintType.HARD_MAX_TASKS_PER_SHIFT:
            is_over_limit = edge.params.get("is_over_limit", False)
            if is_over_limit:
                result.add_hard_violation(
                    f"班次任务数超过上限: {edge.params.get('description', '')}"
                )

    # 生成统计信息
    result.statistics = {
        "total_tasks": len(schedule),
        "unique_nurses": len(set(item.get("nurse_id") for item in schedule if item.get("nurse_id"))),
        "unique_orders": len(set(item.get("order_id") for item in schedule if item.get("order_id"))),
        "hard_violations": len(result.hard_constraint_violations),
        "soft_violations": len(result.soft_constraint_violations),
    }

    return result


def generate_validation_report(result: ValidationResult) -> str:
    """生成验证报告.

    Args:
        result: 验证结果

    Returns:
        str: 格式化的验证报告
    """
    lines = []

    lines.append("=" * 60)
    lines.append("护理排班验证报告")
    lines.append("=" * 60)
    lines.append("")

    # 总体状态
    if result.is_valid:
        lines.append("状态: ✓ 验证通过")
    else:
        lines.append("状态: ✗ 验证失败")

    lines.append("")

    # 统计信息
    if result.statistics:
        lines.append("统计信息:")
        lines.append(f"  总任务数: {result.statistics.get('total_tasks', 0)}")
        lines.append(f"  护士数: {result.statistics.get('unique_nurses', 0)}")
        lines.append(f"  医嘱数: {result.statistics.get('unique_orders', 0)}")
        lines.append("")

    # 硬约束违反
    if result.hard_constraint_violations:
        lines.append(f"硬约束违反 ({len(result.hard_constraint_violations)} 项):")
        for v in result.hard_constraint_violations:
            lines.append(f"  [✗] {v}")
        lines.append("")

    # 软约束违反
    if result.soft_constraint_violations:
        lines.append(f"软约束违反 ({len(result.soft_constraint_violations)} 项):")
        for v in result.soft_constraint_violations:
            lines.append(f"  [!] {v}")
        lines.append("")

    # 警告
    if result.warnings:
        lines.append(f"警告 ({len(result.warnings)} 项):")
        for w in result.warnings:
            lines.append(f"  [!] {w}")
        lines.append("")

    lines.append("=" * 60)

    return "\n".join(lines)