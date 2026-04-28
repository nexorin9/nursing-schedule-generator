"""班次边界约束 - 硬约束：执行时间必须在班次范围内，不能跨越交接时间点。"""

from datetime import time
from typing import Optional

from .variables import ExecutionVariable, CSPModel
from .graph import ConstraintGraph, ConstraintType
from .domain import TimeWindow


def enforce_shift_boundary(csp_model: CSPModel, shifts: list) -> ConstraintGraph:
    """强制执行班次边界约束：执行时间必须在班次开始和结束之间。

    Args:
        csp_model: CSP模型，包含所有执行变量
        shifts: 班次列表

    Returns:
        ConstraintGraph: 包含所有班次边界约束的约束图
    """
    graph = ConstraintGraph()

    # 构建班次时间窗口映射
    shift_windows = {}
    for shift in shifts:
        # 班次有效范围是 [start_time, handover_time)
        # 交接时间点属于下一班次
        shift_windows[shift.type] = TimeWindow(start=shift.start_time, end=shift.handover_time)

    # 为每个变量添加班次边界约束
    for var in csp_model.variables:
        if var.shift_type not in shift_windows:
            continue  # 跳过无效的班次类型

        window = shift_windows[var.shift_type]

        # 添加一元约束：执行时间必须在班次窗口内
        graph.add_unary_constraint(
            var=var,
            constraint_type=ConstraintType.HARD_SHIFT_BOUNDARY,
            weight=1.0,
            window_start=window.start,
            window_end=window.end,
            shift_type=var.shift_type,
        )

    return graph


def enforce_no_cross_handover(
    csp_model: CSPModel,
    handover_points: list,
    orders: list,
) -> ConstraintGraph:
    """强制执行不跨越交接时间点约束。

    执行时间不能发生在交接时间点上（交接时间点属于下一班次）。

    Args:
        csp_model: CSP模型
        handover_points: 交接时间点列表
        orders: 医嘱列表（用于获取间隔信息）

    Returns:
        ConstraintGraph: 包含所有跨越约束的约束图
    """
    graph = ConstraintGraph()

    # 将交接时间点转换为分钟集合
    handover_times_set = set()
    for hp in handover_points:
        handover_times_set.add(hp.time)

    # 构建医嘱ID到间隔的映射
    order_intervals = {order.id: order.interval_hours for order in orders}

    # 检查每个变量：其执行时间不能落在交接时间点
    for var in csp_model.variables:
        # 添加跨越交接点的一元约束
        # 这意味着该变量不能在这些时刻执行
        graph.add_unary_constraint(
            var=var,
            constraint_type=ConstraintType.HARD_CROSS_HANDOVER,
            weight=1.0,
            forbidden_times=list(handover_times_set),
            description=f"变量 {var.variable_id()} 的执行时间不能跨越交接时间点",
        )

    # 添加二元约束：相邻执行时间不能跨越交接点
    # 找到同一医嘱的相邻执行变量
    # 按 order_id 分组
    order_vars: dict[str, list[ExecutionVariable]] = {}
    for var in csp_model.variables:
        if var.order_id not in order_vars:
            order_vars[var.order_id] = []
        order_vars[var.order_id].append(var)

    # 对每组变量按 day_index 和 execution_index 排序
    for order_id, vars_list in order_vars.items():
        sorted_vars = sorted(
            vars_list,
            key=lambda v: (v.day_index, v.execution_index)
        )

        # 检查相邻变量之间是否会跨越交接点
        for i in range(len(sorted_vars) - 1):
            var1 = sorted_vars[i]
            var2 = sorted_vars[i + 1]

            # 如果是同一天或连续天数，且班次相邻，需要检查跨越
            if var1.shift_type != var2.shift_type:
                # 获取相邻班次的交接点
                for hp in handover_points:
                    if hp.from_shift == var1.shift_type:
                        # 检查var1的执行时间是否太接近交接点
                        graph.add_binary_constraint(
                            var1=var1,
                            var2=var2,
                            constraint_type=ConstraintType.HARD_CROSS_HANDOVER,
                            weight=1.0,
                            handover_time=hp.time,
                            description=f"从 {var1.shift_type} 到 {var2.shift_type} 不能跨越交接点 {hp.time}",
                        )

    return graph


def enforce_max_tasks_per_nurse_per_shift(
    csp_model: CSPModel,
    max_tasks: int = 8,
    nurses: Optional[list] = None,
) -> ConstraintGraph:
    """强制执行单班次最大任务数约束。

    同一护士在同一班次内执行的任务数不超过上限。

    Args:
        csp_model: CSP模型
        max_tasks: 单班次最大任务数（默认8个）
        nurses: 护士列表（用于验证）

    Returns:
        ConstraintGraph: 包含最大任务数约束的约束图
    """
    graph = ConstraintGraph()

    # 按 (nurse_id, shift_type, day_index) 分组统计任务数
    # 这个约束实际上需要在求解器层面实现，因为它是"数量"约束
    # 这里我们添加元约束信息，供求解器使用

    # 构建护士班次映射
    nurse_shifts: dict[str, dict[str, list[ExecutionVariable]]] = {}

    for var in csp_model.variables:
        if var.nurse_id is None:
            continue

        if var.nurse_id not in nurse_shifts:
            nurse_shifts[var.nurse_id] = {}

        key = f"{var.shift_type}_{var.day_index}"
        if key not in nurse_shifts[var.nurse_id]:
            nurse_shifts[var.nurse_id][key] = []

        nurse_shifts[var.nurse_id][key].append(var)

    # 为每个 (护士, 班次, 天) 组合添加约束
    for nurse_id, shifts_dict in nurse_shifts.items():
        for key, vars_in_shift in shifts_dict.items():
            # 为每个变量添加约束（标记当前班次任务数）
            # 超过上限时添加警告信息
            for var in vars_in_shift:
                description = f"护士 {nurse_id} 在 {key} 有 {len(vars_in_shift)} 个任务"
                if len(vars_in_shift) > max_tasks:
                    description += f"，超过上限 {max_tasks}"
                graph.add_unary_constraint(
                    var=var,
                    constraint_type=ConstraintType.HARD_MAX_TASKS_PER_SHIFT,
                    weight=1.0,
                    max_tasks=max_tasks,
                    current_count=len(vars_in_shift),
                    shift_key=key,
                    description=description,
                    is_over_limit=len(vars_in_shift) > max_tasks,
                )

    return graph


def validate_shift_boundary_enforcement(
    variables: list[ExecutionVariable],
    shifts: list,
    handover_points: list,
) -> tuple[bool, list[str]]:
    """验证执行时间是否满足班次边界约束。

    Args:
        variables: 执行变量列表
        shifts: 班次列表
        handover_points: 交接时间点列表

    Returns:
        (是否满足约束, 违反约束的列表)
    """
    violations = []

    # 构建班次窗口映射
    shift_windows = {}
    for shift in shifts:
        shift_windows[shift.type] = TimeWindow(start=shift.start_time, end=shift.handover_time)

    # 构建交接时间点集合
    handover_times = {hp.time for hp in handover_points}

    # 获取变量的实际执行时间（从域中检查）
    for var in variables:
        if var.shift_type not in shift_windows:
            continue

        window = shift_windows[var.shift_type]
        domain = var.get_domain() if hasattr(var, 'get_domain') else []

        # 检查域中的时间点是否都在窗口内
        for t in domain:
            if not window.contains(t):
                violations.append(
                    f"变量 {var.variable_id()} 的时间点 {t} 超出班次 {var.shift_type} 范围 "
                    f"({window.start} - {window.end})"
                )

            # 检查是否跨越交接点
            if t in handover_times:
                violations.append(
                    f"变量 {var.variable_id()} 的执行时间 {t} 落在交接时间点上"
                )

    return (len(violations) == 0, violations)


def get_shift_handover_conflicts(
    variables: list[ExecutionVariable],
    handover_points: list,
) -> list[str]:
    """识别可能跨越交接时间点的变量对。

    Args:
        variables: 执行变量列表
        handover_points: 交接时间点列表

    Returns:
        可能冲突的变量对描述列表
    """
    conflicts = []

    # 按医嘱分组
    order_vars: dict[str, list[ExecutionVariable]] = {}
    for var in variables:
        if var.order_id not in order_vars:
            order_vars[var.order_id] = []
        order_vars[var.order_id].append(var)

    # 排序并检查相邻执行
    for order_id, vars_list in order_vars.items():
        sorted_vars = sorted(
            vars_list,
            key=lambda v: (v.day_index, v.shift_type, v.execution_index)
        )

        for i in range(len(sorted_vars) - 1):
            var1 = sorted_vars[i]
            var2 = sorted_vars[i + 1]

            # 如果是连续班次，检查交接点
            for hp in handover_points:
                if hp.from_shift == var1.shift_type and hp.to_shift == var2.shift_type:
                    # 这两个变量在交接点两侧，需要特别关注
                    conflicts.append(
                        f"医嘱 {order_id}: {var1.variable_id()} ({var1.shift_type}) "
                        f"-> {var2.variable_id()} ({var2.shift_type}) 跨越交接点 {hp.time}"
                    )

    return conflicts


def calculate_shift_coverage(
    variables: list[ExecutionVariable],
    shifts: list,
) -> dict[str, dict[str, int]]:
    """计算每个班次的任务覆盖情况。

    Args:
        variables: 执行变量列表
        shifts: 班次列表

    Returns:
        按班次类型统计的任务数字典
    """
    coverage = {}

    for shift in shifts:
        coverage[shift.type] = {"total": 0, "by_day": {}}

    for var in variables:
        if var.shift_type in coverage:
            coverage[var.shift_type]["total"] += 1
            day_key = f"day_{var.day_index}"
            if day_key not in coverage[var.shift_type]["by_day"]:
                coverage[var.shift_type]["by_day"][day_key] = 0
            coverage[var.shift_type]["by_day"][day_key] += 1

    return coverage