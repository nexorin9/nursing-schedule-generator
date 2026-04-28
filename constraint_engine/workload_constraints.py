"""护士工作负载均衡约束模块"""
from dataclasses import dataclass
from typing import Optional
from .variables import ExecutionVariable


@dataclass
class NurseWorkload:
    """单个护士的工作负载统计"""
    nurse_id: str
    shift_type: str
    day_index: int
    task_count: int
    total_duration_minutes: int


def calculate_workload(variables: list[ExecutionVariable], nurses: list) -> dict[str, dict[tuple, NurseWorkload]]:
    """
    计算每个护士在每个班次的工作负载。

    Args:
        variables: 执行变量列表
        nurses: 护士列表（用于验证护士存在性）

    Returns:
        dict: {nurse_id: {(shift_type, day_index): NurseWorkload}}
    """
    workload_map: dict[str, dict[tuple, NurseWorkload]] = {}

    for var in variables:
        # 只处理已分配护士的变量
        if var.nurse_id is None:
            continue

        nurse_id = var.nurse_id
        key = (var.shift_type, var.day_index)

        if nurse_id not in workload_map:
            workload_map[nurse_id] = {}

        if key not in workload_map[nurse_id]:
            workload_map[nurse_id][key] = NurseWorkload(
                nurse_id=nurse_id,
                shift_type=var.shift_type,
                day_index=var.day_index,
                task_count=0,
                total_duration_minutes=0
            )

        wl = workload_map[nurse_id][key]
        wl.task_count += 1
        # duration_minutes 从 params 或默认值获取（这里简化处理）
        wl.total_duration_minutes += 30  # 默认30分钟

    return workload_map


def balance_workload_constraint(model, variables: list[ExecutionVariable], nurses: list, max_workload_diff: int = 3) -> None:
    """
    添加工作负载均衡软约束：同一病区护士的任务数差异不超过 max_workload_diff。

    这是一个软约束，通过惩罚目标函数实现。

    Args:
        model: OR-Tools CP-SAT 模型
        variables: 执行变量列表
        nurses: 护士列表
        max_workload_diff: 最大允许的工作量差异
    """
    pass  # 待求解器集成时实现


def preferred_time_soft_constraint(model, variables: list[ExecutionVariable], preferences: dict[str, list[int]]) -> None:
    """
    添加偏好时间软约束：尽量在护士偏好时间执行任务。

    Args:
        model: OR-Tools CP-SAT 模型
        variables: 执行变量列表
        preferences: {nurse_id: [preferred_hour_0, preferred_hour_1, ...]}
    """
    pass  # 待求解器集成时实现


def calculate_workload_stats(workload_map: dict[str, dict[tuple, NurseWorkload]]) -> dict:
    """
    计算工作负载统计数据。

    Args:
        workload_map: calculate_workload() 返回的工作负载映射

    Returns:
        dict: 包含均值、最大值、最小值、标准差等统计信息
    """
    all_counts = []
    for nurse_shifts in workload_map.values():
        for wl in nurse_shifts.values():
            all_counts.append(wl.task_count)

    if not all_counts:
        return {
            "mean": 0.0,
            "max": 0,
            "min": 0,
            "std": 0.0,
            "total_tasks": 0
        }

    import statistics
    mean_val = statistics.mean(all_counts)
    return {
        "mean": mean_val,
        "max": max(all_counts),
        "min": min(all_counts),
        "std": statistics.stdev(all_counts) if len(all_counts) > 1 else 0.0,
        "total_tasks": sum(all_counts)
    }


def get_nurse_workload(nurse_id: str, workload_map: dict[str, dict[tuple, NurseWorkload]]) -> dict[tuple, NurseWorkload]:
    """获取指定护士的工作负载"""
    return workload_map.get(nurse_id, {})


def format_workload_report(workload_map: dict[str, dict[tuple, NurseWorkload]]) -> str:
    """格式化工作负载报告"""
    lines = ["护士工作负载报告", "=" * 50]

    for nurse_id, shifts in sorted(workload_map.items()):
        lines.append(f"\n护士 {nurse_id}:")
        total_tasks = 0
        total_duration = 0
        for (shift_type, day_index), wl in sorted(shifts.items(), key=lambda x: (x[0][1], x[0][0])):
            lines.append(f"  班次 {shift_type} 第{day_index}天: {wl.task_count} 任务, {wl.total_duration_minutes} 分钟")
            total_tasks += wl.task_count
            total_duration += wl.total_duration_minutes
        lines.append(f"  合计: {total_tasks} 任务, {total_duration} 分钟")

    stats = calculate_workload_stats(workload_map)
    lines.append(f"\n统计: 均值={stats['mean']:.1f}, 最大={stats['max']}, 最小={stats['min']}, 标准差={stats['std']:.2f}")

    return "\n".join(lines)