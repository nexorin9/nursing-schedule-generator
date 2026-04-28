"""CLI conflict-report command - 输出冲突报告."""

import json
import logging
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree

from constraint_engine.solver import NursingScheduleSolver, SolverResult

console = Console()
logger = logging.getLogger(__name__)


def load_conflict_report_from_json(file_path: str) -> dict:
    """从JSON文件加载冲突报告.

    Args:
        file_path: JSON文件路径

    Returns:
        dict: 冲突报告字典
    """
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def analyze_conflicts(
    schedule_data: dict,
    orders: list,
    nurses: list,
    shifts: list,
) -> dict:
    """分析排班数据中的冲突.

    Args:
        schedule_data: 包含 schedule, shift_schedule 等的字典
        orders: 医嘱列表
        nurses: 护士列表
        shifts: 班次列表

    Returns:
        dict: 分析结果
    """
    from constraint_engine.variables import ExecutionVariable, CSPModel
    from constraint_engine.graph import ConstraintGraph, ConstraintType

    schedule = schedule_data.get("schedule", [])
    if not schedule:
        return {
            "type": "empty_schedule",
            "statistics": {},
            "constraints": ["排班数据为空"],
            "analysis": "无冲突可分析",
        }

    # 构建CSP模型
    csp_model = CSPModel()
    for item in schedule:
        var = ExecutionVariable(
            order_id=item.get("order_id", ""),
            patient_id=item.get("patient_id", ""),
            nurse_id=item.get("nurse_id", ""),
            day_index=item.get("day_index", 0),
            shift_type=item.get("shift_type", ""),
            execution_index=item.get("execution_index", 0),
        )
        csp_model.add_variable(var)

        # 从排班数据中提取可行域（执行时间）
        from datetime import time
        exec_time_str = item.get("execution_time", "08:00")
        if isinstance(exec_time_str, str):
            parts = exec_time_str.split(":")
            exec_time = time(int(parts[0]), int(parts[1]))
        else:
            exec_time = exec_time_str
        csp_model.set_domain(var, [exec_time])

    # 构建约束图
    graph = ConstraintGraph()

    # 按医嘱分组
    order_vars = {}
    for var in csp_model.variables:
        if var.order_id not in order_vars:
            order_vars[var.order_id] = []
        order_vars[var.order_id].append(var)

    # 添加间隔约束
    order_intervals = {}
    for order in orders:
        if hasattr(order, 'interval_hours'):
            order_intervals[order.id] = order.interval_hours

    for order_id, vars_list in order_vars.items():
        sorted_vars = sorted(vars_list, key=lambda v: (v.day_index, v.execution_index))
        interval_hours = order_intervals.get(order_id, 8.0)
        interval_minutes = int(interval_hours * 60) - 15

        for i in range(len(sorted_vars) - 1):
            var1 = sorted_vars[i]
            var2 = sorted_vars[i + 1]
            if var1.day_index == var2.day_index:
                graph.add_binary_constraint(
                    var1, var2,
                    ConstraintType.HARD_MIN_INTERVAL,
                    params={"min_interval_minutes": interval_minutes}
                )

    # 添加互斥约束
    nurse_shift_vars = {}
    for var in csp_model.variables:
        key = (var.nurse_id, var.day_index, var.shift_type)
        if key not in nurse_shift_vars:
            nurse_shift_vars[key] = []
        nurse_shift_vars[key].append(var)

    for key, vars_list in nurse_shift_vars.items():
        for i in range(len(vars_list)):
            for j in range(i + 1, len(vars_list)):
                graph.add_binary_constraint(
                    vars_list[i], vars_list[j],
                    ConstraintType.HARD_MUTUAL_EXCLUSION,
                    params={"min_diff_minutes": 30}
                )

    # 分析统计
    nurse_task_count = {}
    shift_task_count = {}
    order_task_count = {}

    for item in schedule:
        nurse_id = item.get("nurse_id", "")
        shift_type = item.get("shift_type", "")
        order_id = item.get("order_id", "")

        nurse_task_count[nurse_id] = nurse_task_count.get(nurse_id, 0) + 1

        shift_key = f"{item.get('day_index', 0)}-{shift_type}"
        shift_task_count[shift_key] = shift_task_count.get(shift_key, 0) + 1

        order_task_count[order_id] = order_task_count.get(order_id, 0) + 1

    # 找出最拥挤的护士和时段
    most_loaded_nurse = max(nurse_task_count.items(), key=lambda x: x[1], default=(None, 0))
    most_loaded_shift = max(shift_task_count.items(), key=lambda x: x[1], default=(None, 0))
    most_orders_order = max(order_task_count.items(), key=lambda x: x[1], default=(None, 0))

    analysis = {
        "type": "conflict_analysis",
        "statistics": {
            "total_tasks": len(schedule),
            "unique_nurses": len(nurse_task_count),
            "unique_orders": len(order_task_count),
            "n_constraints": len(graph.edges),
        },
        "constraints": [],
        "analysis": "冲突分析报告",
        "most_loaded_nurse": {"nurse_id": most_loaded_nurse[0], "task_count": most_loaded_nurse[1]},
        "most_loaded_shift": {"shift_key": most_loaded_shift[0], "task_count": most_loaded_shift[1]},
        "most_orders_order": {"order_id": most_orders_order[0], "exec_count": most_orders_order[1]},
    }

    # 分析可能的约束冲突
    hints = []

    # 检查护士超负荷
    overloaded_nurses = [(n, c) for n, c in nurse_task_count.items() if c > 8]
    if overloaded_nurses:
        hints.append(f"- 护士超负荷: {len(overloaded_nurses)} 名护士任务数超过8")
        for nurse_id, count in overloaded_nurses[:5]:
            hints.append(f"  · {nurse_id}: {count} 个任务")

    # 检查同班次互斥冲突（同一护士同一班次多个任务时间过近）
    from datetime import time as time_cls
    time_conflicts = []
    for key, items in nurse_shift_vars.items():
        if len(items) > 1:
            # 检查时间冲突
            times = []
            for var in items:
                exec_time_str = next((s.get("execution_time") for s in schedule if
                    s.get("nurse_id") == var.nurse_id and
                    s.get("day_index") == var.day_index and
                    s.get("shift_type") == var.shift_type), None)
                if exec_time_str:
                    parts = exec_time_str.split(":")
                    times.append(int(parts[0]) * 60 + int(parts[1]))

            times.sort()
            for i in range(len(times) - 1):
                if times[i + 1] - times[i] < 30:
                    time_conflicts.append({
                        "nurse_id": key[0],
                        "day_index": key[1],
                        "shift_type": key[2],
                        "gap_minutes": times[i + 1] - times[i],
                    })

    if time_conflicts:
        hints.append(f"- 时间冲突: {len(time_conflicts)} 对任务时间间隔不足30分钟")
        for tc in time_conflicts[:5]:
            hints.append(f"  · 护士 {tc['nurse_id']} 在第{tc['day_index']}天{tc['shift_type']}班次有{tc['gap_minutes']}分钟间隔")

    # 检查间隔约束违反
    interval_violations = []
    for order_id, vars_list in order_vars.items():
        sorted_vars = sorted(vars_list, key=lambda v: v.day_index)
        interval_minutes = int(order_intervals.get(order_id, 8.0) * 60) - 15

        for i in range(len(sorted_vars) - 1):
            if sorted_vars[i].day_index == sorted_vars[i + 1].day_index:
                # 找到对应的时间
                time1 = next((s.get("execution_minutes", 0) for s in schedule if
                    s.get("order_id") == sorted_vars[i].order_id and
                    s.get("day_index") == sorted_vars[i].day_index), 0)
                time2 = next((s.get("execution_minutes", 0) for s in schedule if
                    s.get("order_id") == sorted_vars[i + 1].order_id and
                    s.get("day_index") == sorted_vars[i + 1].day_index), 0)

                if time2 - time1 < interval_minutes:
                    interval_violations.append({
                        "order_id": order_id,
                        "gap_minutes": time2 - time1,
                        "required_minutes": interval_minutes,
                    })

    if interval_violations:
        hints.append(f"- 间隔违反: {len(interval_violations)} 条医嘱执行间隔不足")
        for iv in interval_violations[:5]:
            hints.append(f"  · {iv['order_id']}: 间隔{iv['gap_minutes']}分钟（要求≥{iv['required_minutes']}分钟）")

    analysis["constraints"] = hints

    return analysis


def format_conflict_report(conflict_report: dict, verbose: bool = False) -> str:
    """格式化冲突报告为可读字符串.

    Args:
        conflict_report: 冲突报告字典
        verbose: 是否详细输出

    Returns:
        str: 格式化的报告字符串
    """
    lines = []
    lines.append("=" * 60)
    lines.append("冲突分析报告")
    lines.append("=" * 60)

    report_type = conflict_report.get("type", "unknown")
    lines.append(f"报告类型: {report_type}")

    stats = conflict_report.get("statistics", {})
    if stats:
        lines.append("")
        lines.append("统计信息:")
        for key, value in stats.items():
            lines.append(f"  {key}: {value}")

    most_loaded = conflict_report.get("most_loaded_nurse", {})
    if most_loaded.get("nurse_id"):
        lines.append("")
        lines.append(f"最繁忙护士: {most_loaded['nurse_id']} ({most_loaded.get('task_count', 0)} 个任务)")

    most_loaded_shift = conflict_report.get("most_loaded_shift", {})
    if most_loaded_shift.get("shift_key"):
        lines.append(f"最繁忙班次: {most_loaded_shift['shift_key']} ({most_loaded_shift.get('task_count', 0)} 个任务)")

    constraints = conflict_report.get("constraints", [])
    if constraints:
        lines.append("")
        lines.append("冲突详情:")
        for constraint in constraints:
            lines.append(f"  {constraint}")

    analysis = conflict_report.get("analysis", "")
    if analysis and analysis != "冲突分析报告":
        lines.append("")
        lines.append(f"分析: {analysis}")

    lines.append("=" * 60)

    return "\n".join(lines)


def print_conflict_report(conflict_report: dict, verbose: bool = False):
    """打印冲突报告到控制台.

    Args:
        conflict_report: 冲突报告字典
        verbose: 是否详细输出
    """
    console.print()

    report_type = conflict_report.get("type", "unknown")

    if report_type == "empty_schedule":
        console.print(Panel.fit(
            "[yellow]⚠ 排班数据为空[/yellow]",
            title="冲突报告",
            border_style="yellow",
        ))
        console.print("无冲突可分析。")
        return

    if report_type == "no_solution":
        console.print(Panel.fit(
            "[red]✗ 求解器无解[/red]",
            title="冲突报告",
            border_style="red",
        ))
    else:
        console.print(Panel.fit(
            "[cyan]冲突分析报告[/cyan]",
            title="分析完成",
            border_style="cyan",
        ))

    console.print()

    # 统计信息表
    stats = conflict_report.get("statistics", {})
    if stats:
        stats_table = Table(title="统计信息", show_header=True, header_style="bold cyan")
        stats_table.add_column("指标", style="cyan")
        stats_table.add_column("值", justify="right", style="white")

        for key, value in stats.items():
            display_key = {
                "total_tasks": "总任务数",
                "unique_nurses": "护士数",
                "unique_orders": "医嘱数",
                "n_constraints": "约束数",
                "num_variables": "变量数",
                "num_conflicts": "冲突数",
            }.get(key, key)
            stats_table.add_row(display_key, str(value))

        console.print(stats_table)
        console.print()

    # 最繁忙护士/班次
    most_loaded_nurse = conflict_report.get("most_loaded_nurse", {})
    most_loaded_shift = conflict_report.get("most_loaded_shift", {})
    most_orders_order = conflict_report.get("most_orders_order", {})

    if most_loaded_nurse.get("nurse_id"):
        console.print(f"[yellow]最繁忙护士:[/yellow] {most_loaded_nurse['nurse_id']} ({most_loaded_nurse.get('task_count', 0)} 个任务)")

    if most_loaded_shift.get("shift_key"):
        console.print(f"[yellow]最繁忙班次:[/yellow] {most_loaded_shift['shift_key']} ({most_loaded_shift.get('task_count', 0)} 个任务)")

    if most_orders_order.get("order_id"):
        console.print(f"[yellow]执行最多医嘱:[/yellow] {most_orders_order['order_id']} ({most_orders_order.get('exec_count', 0)} 次)")

    console.print()

    # 冲突详情
    constraints = conflict_report.get("constraints", [])
    if constraints:
        console.print(Panel.fit(
            f"[red]冲突详情 ({len(constraints)} 项)[/red]",
            title="冲突",
            border_style="red",
        ))

        constraint_tree = Tree("[red]约束冲突[/red]")
        for i, constraint in enumerate(constraints, 1):
            constraint_tree.add(f"[red]#{i}:[/red] {constraint}")

        console.print(constraint_tree)
    else:
        console.print(Panel.fit(
            "[green]✓ 未检测到明显冲突[/green]",
            title="分析结果",
            border_style="green",
        ))

    # 详细文本报告
    if verbose:
        console.print()
        console.print("[cyan]详细报告:[/cyan]")
        console.print(format_conflict_report(conflict_report, verbose=verbose))


@click.command()
@click.option(
    "--schedule", "-s",
    required=True,
    type=click.Path(exists=True),
    help="排班文件路径（JSON格式，包含 schedule, orders, nurses 等）"
)
@click.option(
    "--data", "-d",
    default=None,
    type=click.Path(exists=True),
    help="包含医嘱和护士数据的文件路径（JSON格式）"
)
@click.option(
    "--shift-config", "-c",
    default=None,
    type=click.Path(exists=True),
    help="班次配置文件路径（YAML格式）"
)
@click.option(
    "--output", "-o",
    default=None,
    type=click.Path(),
    help="冲突报告输出文件路径"
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    help="详细输出"
)
def conflict_report(schedule, data, shift_config, output, verbose):
    """分析排班冲突并生成报告

    当求解器无解或需要分析现有排班的冲突点时使用。
    输出哪些约束相互矛盾、哪个护士/时段最拥挤等信息。

    示例:

        nursing-schedule conflict-report --schedule schedule.json

        nursing-schedule conflict-report -s schedule.json -d data.json -v
    """
    if verbose:
        logging.basicConfig(level=logging.INFO)

    try:
        # 加载排班数据
        schedule_data = load_conflict_report_from_json(schedule)

        # 加载医嘱和护士数据（如果提供）
        orders = []
        nurses = []
        shifts = []

        if data:
            import yaml
            with open(data, "r", encoding="utf-8") as f:
                data_content = json.load(f)

            # 重建 orders
            if "orders" in data_content:
                from data.models import LongTermOrder
                from datetime import time as time_cls
                for order_data in data_content["orders"]:
                    order = LongTermOrder(
                        id=order_data["id"],
                        patient_id=order_data["patient_id"],
                        patient_name=order_data.get("patient_name", ""),
                        drug_name=order_data["drug_name"],
                        dosage=order_data.get("dosage", ""),
                        unit=order_data.get("unit", ""),
                        interval_hours=float(order_data["interval_hours"]),
                        preferred_window_start=time_cls(*[int(x) for x in order_data["preferred_window_start"].split(":")]),
                        preferred_window_end=time_cls(*[int(x) for x in order_data["preferred_window_end"].split(":")]),
                        nurse_id=order_data.get("nurse_id"),
                        route=order_data.get("route", "口服"),
                    )
                    orders.append(order)

            # 重建 nurses
            if "nurses" in data_content:
                from data.models import Nurse
                for nurse_data in data_content["nurses"]:
                    nurse = Nurse(
                        id=nurse_data["id"],
                        name=nurse_data["name"],
                        station_id=nurse_data["station_id"],
                        shift_type=nurse_data.get("shift_type", "mixed"),
                        preferences=nurse_data.get("preferences"),
                    )
                    nurses.append(nurse)

        # 加载班次配置
        if shift_config and Path(shift_config).exists():
            import yaml
            with open(shift_config, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
            from data.models import Shift
            for s in config.get("shifts", []):
                parts = s["start_time"].split(":")
                shift = Shift(
                    type=s["type"],
                    start_time=time_cls(int(parts[0]), int(parts[1])),
                    end_time=time_cls(*[int(x) for x in s["end_time"].split(":")]),
                    handover_time=time_cls(*[int(x) for x in s["handover_time"].split(":")]),
                )
                shifts.append(shift)
        else:
            from data.shift_schedule import ShiftSchedule
            shift_schedule = ShiftSchedule.create_8h_three_shift()
            shifts = shift_schedule.shifts

        # 分析冲突
        result = analyze_conflicts(schedule_data, orders, nurses, shifts)

        # 打印报告
        print_conflict_report(result, verbose=verbose)

        # 输出到文件
        if output:
            with open(output, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            console.print()
            console.print(f"[green]冲突报告已保存到: {output}[/green]")

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise click.Abort()