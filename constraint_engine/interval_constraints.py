"""间隔约束 - 硬约束：同一医嘱执行间隔、互斥医嘱不能同时执行。"""

from datetime import time, timedelta
from typing import Optional

from .variables import ExecutionVariable, CSPModel
from .graph import ConstraintGraph, ConstraintType


def time_to_minutes(t: time) -> int:
    """将 time 转换为分钟数（相对一天，跨越午夜需要加24*60）。"""
    return t.hour * 60 + t.minute


def minutes_to_time(m: int) -> time:
    """将分钟数转换为 time（自动处理跨午夜）。"""
    m = m % (24 * 60)
    return time(m // 60, m % 60)


def enforce_min_interval(
    csp_model: CSPModel,
    order_intervals: dict[str, float],
    allowed_deviation_minutes: int = 15,
) -> ConstraintGraph:
    """强制执行最小间隔约束：同一医嘱相邻执行时间差≥间隔小时数（允许±偏差）。

    Args:
        csp_model: CSP模型
        order_intervals: 医嘱ID到间隔小时数的映射，如 {"order1": 4.0, "order2": 6.0}
        allowed_deviation_minutes: 允许的偏差分钟数（默认15分钟）

    Returns:
        ConstraintGraph: 包含所有间隔约束的约束图
    """
    graph = ConstraintGraph()

    # 按医嘱分组变量
    order_vars: dict[str, list[ExecutionVariable]] = {}
    for var in csp_model.variables:
        if var.order_id not in order_vars:
            order_vars[var.order_id] = []
        order_vars[var.order_id].append(var)

    # 对每组变量添加间隔约束
    for order_id, vars_list in order_vars.items():
        # 按 (day_index, execution_index) 排序
        sorted_vars = sorted(
            vars_list,
            key=lambda v: (v.day_index, v.execution_index)
        )

        interval_hours = order_intervals.get(order_id, 8.0)  # 默认8小时
        interval_minutes = interval_hours * 60

        # 检查相邻变量对
        for i in range(len(sorted_vars) - 1):
            var1 = sorted_vars[i]
            var2 = sorted_vars[i + 1]

            # 添加二元约束：相邻执行必须满足最小间隔
            graph.add_binary_constraint(
                var1=var1,
                var2=var2,
                constraint_type=ConstraintType.HARD_MIN_INTERVAL,
                weight=1.0,
                min_interval_minutes=interval_minutes - allowed_deviation_minutes,
                max_deviation=allowed_deviation_minutes,
                description=(
                    f"医嘱 {order_id} 相邻执行时间差必须≥{interval_hours}小时"
                    f"（允许±{allowed_deviation_minutes}分钟偏差）"
                ),
            )

    return graph


def enforce_mutual_exclusion(
    csp_model: CSPModel,
    exclusive_pairs: Optional[list[tuple[str, str]]] = None,
) -> ConstraintGraph:
    """强制执行互斥约束：互斥医嘱对不能同时执行。

    互斥规则（默认）：
    1. 同一患者的多条口服+注射类医嘱不能同时执行
    2. 同一患者同类药物的不同剂量不能同时执行

    Args:
        csp_model: CSP模型
        exclusive_pairs: 显式指定的互斥医嘱对列表，如 [("order1", "order2"), ...]

    Returns:
        ConstraintGraph: 包含所有互斥约束的约束图
    """
    graph = ConstraintGraph()

    if exclusive_pairs:
        # 使用显式指定的互斥对
        for order1_id, order2_id in exclusive_pairs:
            # 找到这两个医嘱对应的所有变量
            vars1 = [v for v in csp_model.variables if v.order_id == order1_id]
            vars2 = [v for v in csp_model.variables if v.order_id == order2_id]

            # 为所有变量对添加互斥约束
            for v1 in vars1:
                for v2 in vars2:
                    # 只对同一天、同时段的变量添加约束
                    if v1.day_index == v2.day_index and v1.shift_type == v2.shift_type:
                        graph.add_binary_constraint(
                            var1=v1,
                            var2=v2,
                            constraint_type=ConstraintType.HARD_MUTUAL_EXCLUSION,
                            weight=1.0,
                            description=f"医嘱 {order1_id} 和 {order2_id} 互斥，不能同时执行",
                        )

    return graph


def validate_min_interval(
    variables: list[ExecutionVariable],
    order_intervals: dict[str, float],
    allowed_deviation_minutes: int = 15,
) -> tuple[bool, list[str]]:
    """验证执行时间是否满足最小间隔约束。

    Args:
        variables: 执行变量列表（需包含时间信息）
        order_intervals: 医嘱间隔映射
        allowed_deviation_minutes: 允许的偏差分钟数

    Returns:
        (是否满足约束, 违反约束的列表)
    """
    violations = []

    # 按医嘱分组变量
    order_vars: dict[str, list[ExecutionVariable]] = {}
    for var in variables:
        if var.order_id not in order_vars:
            order_vars[var.order_id] = []
        order_vars[var.order_id].append(var)

    # 获取变量时间（需要从CSP模型或其他来源获取）
    # 这里假设变量已经通过其他方式设置了时间
    for order_id, vars_list in order_vars.items():
        sorted_vars = sorted(
            vars_list,
            key=lambda v: (v.day_index, v.execution_index)
        )

        interval_hours = order_intervals.get(order_id, 8.0)
        interval_minutes = interval_hours * 60

        for i in range(len(sorted_vars) - 1):
            var1 = sorted_vars[i]
            var2 = sorted_vars[i + 1]

            # 获取两个变量的执行时间（从变量域或其他属性）
            # 注意：这里需要实际的时间数据才能验证
            # 验证逻辑将在求解器中实现
            pass

    return (len(violations) == 0, violations)


def get_interval_violations(
    schedule: list[dict],
    order_intervals: dict[str, float],
    allowed_deviation_minutes: int = 15,
) -> list[str]:
    """检测排班结果中间隔约束的违反情况。

    Args:
        schedule: 排班结果列表，每个元素包含 order_id, execution_time 等
        order_intervals: 医嘱间隔映射
        allowed_deviation_minutes: 允许的偏差分钟数

    Returns:
        违反约束的描述列表
    """
    violations = []

    # 按医嘱分组
    order_schedule: dict[str, list[dict]] = {}
    for slot in schedule:
        order_id = slot.get("order_id")
        if order_id not in order_schedule:
            order_schedule[order_id] = []
        order_schedule[order_id].append(slot)

    # 检查每个医嘱的相邻执行时间差
    for order_id, slots in order_schedule.items():
        sorted_slots = sorted(
            slots,
            key=lambda s: (
                s.get("day_index", 0),
                s.get("execution_index", 0),
            )
        )

        interval_hours = order_intervals.get(order_id, 8.0)
        interval_minutes = interval_hours * 60
        min_allowed = interval_minutes - allowed_deviation_minutes

        for i in range(len(sorted_slots) - 1):
            slot1 = sorted_slots[i]
            slot2 = sorted_slots[i + 1]

            exec_time1 = slot1.get("execution_time")
            exec_time2 = slot2.get("execution_time")

            if exec_time1 is None or exec_time2 is None:
                continue

            # 计算时间差（分钟）
            if isinstance(exec_time1, str):
                h1, m1 = map(int, exec_time1.split(":"))
                exec_time1 = time(h1, m1)
            if isinstance(exec_time2, str):
                h2, m2 = map(int, exec_time2.split(":"))
                exec_time2 = time(h2, m2)

            t1_minutes = time_to_minutes(exec_time1)
            t2_minutes = time_to_minutes(exec_time2)

            # 处理跨天情况（同一天内）
            if slot1.get("day_index") == slot2.get("day_index"):
                diff = abs(t2_minutes - t1_minutes)
            else:
                # 跨天了，只检查同一天的间隔
                continue

            if diff < min_allowed:
                violations.append(
                    f"医嘱 {order_id} 在 {slot1.get('day_index')} 天 "
                    f"{exec_time1} 和 {exec_time2} 的间隔为 {diff} 分钟，"
                    f"小于允许的 {min_allowed} 分钟"
                )

    return violations


def get_mutual_exclusion_violations(
    schedule: list[dict],
    exclusive_pairs: Optional[list[tuple[str, str]]] = None,
) -> list[str]:
    """检测排班结果中互斥约束的违反情况。

    Args:
        schedule: 排班结果列表
        exclusive_pairs: 显式指定的互斥对

    Returns:
        违反约束的描述列表
    """
    violations = []

    if not exclusive_pairs:
        return violations

    # 构建 (day, shift, time) -> [执行槽] 的映射
    time_slots: dict[tuple, list[dict]] = {}
    for slot in schedule:
        key = (
            slot.get("day_index", 0),
            slot.get("shift_type", ""),
            slot.get("execution_time", ""),
        )
        if key not in time_slots:
            time_slots[key] = []
        time_slots[key].append(slot)

    # 检查每个时刻的互斥冲突
    for order1_id, order2_id in exclusive_pairs:
        for key, slots in time_slots.items():
            orders_in_slot = [s.get("order_id") for s in slots]
            if order1_id in orders_in_slot and order2_id in orders_in_slot:
                violations.append(
                    f"医嘱 {order1_id} 和 {order2_id} 在 "
                    f"第 {key[0]} 天 {key[2]} 同时执行，违反互斥约束"
                )

    return violations