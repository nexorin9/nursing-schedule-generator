"""CLI validate command - 验证排班约束满足情况."""

import json
import logging
from datetime import time as time_cls
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree

from constraint_engine.graph import ConstraintGraph, ConstraintType
from constraint_engine.solution_validator import (
    validate_solution,
    generate_validation_report,
    ValidationResult,
)

console = Console()
logger = logging.getLogger(__name__)


def load_schedule_from_json(file_path: str) -> dict:
    """从JSON文件加载排班数据.

    Args:
        file_path: JSON文件路径

    Returns:
        dict: 包含 schedule, shift_schedule 等的字典
    """
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def load_schedule_from_csv(file_path: str) -> list[dict]:
    """从CSV文件加载排班数据.

    Args:
        file_path: CSV文件路径

    Returns:
        list[dict]: 排班条目列表
    """
    import csv

    schedule = []
    with open(file_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            schedule.append({
                "order_id": row.get("order_id", ""),
                "nurse_id": row.get("nurse_id", ""),
                "patient_id": row.get("patient_id", ""),
                "execution_time": row.get("execution_time", ""),
                "duration_minutes": int(row.get("duration_minutes", 15)),
                "day_index": int(row.get("day_index", 0)),
                "shift_type": row.get("shift_type", ""),
            })
    return schedule


def load_orders_and_nurses_from_json(file_path: str) -> tuple[list, list]:
    """从JSON文件加载医嘱和护士数据.

    Args:
        file_path: JSON文件路径

    Returns:
        tuple: (orders, nurses) 列表
    """
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 重建 orders
    orders = []
    if "orders" in data:
        for order_data in data["orders"]:
            from data.models import LongTermOrder
            from datetime import time as time_cls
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
    nurses = []
    if "nurses" in data:
        for nurse_data in data["nurses"]:
            from data.models import Nurse
            nurse = Nurse(
                id=nurse_data["id"],
                name=nurse_data["name"],
                station_id=nurse_data["station_id"],
                shift_type=nurse_data.get("shift_type", "mixed"),
                preferences=nurse_data.get("preferences"),
            )
            nurses.append(nurse)

    return orders, nurses


def parse_time(time_str: str) -> time_cls:
    """解析时间字符串.

    Args:
        time_str: 时间字符串 (HH:MM)

    Returns:
        time_cls: 时间对象
    """
    if isinstance(time_str, time_cls):
        return time_str
    parts = time_str.split(":")
    return time_cls(int(parts[0]), int(parts[1]))


def load_shifts_from_config(config_path: Optional[str]) -> list:
    """加载班次配置.

    Args:
        config_path: YAML配置文件路径

    Returns:
        list: 班次列表
    """
    from data.models import Shift
    from data.shift_schedule import ShiftSchedule
    import yaml

    if config_path and Path(config_path).exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        shifts = []
        for s in config.get("shifts", []):
            shift = Shift(
                type=s["type"],
                start_time=parse_time(s["start_time"]),
                end_time=parse_time(s["end_time"]),
                handover_time=parse_time(s["handover_time"]),
            )
            shifts.append(shift)
        return shifts
    else:
        shift_schedule = ShiftSchedule.create_8h_three_shift()
        return shift_schedule.shifts


def rebuild_constraint_graph(schedule: list[dict], orders: list) -> ConstraintGraph:
    """重建约束图.

    Args:
        schedule: 排班列表
        orders: 医嘱列表

    Returns:
        ConstraintGraph: 约束图
    """
    from constraint_engine.variables import ExecutionVariable, CSPModel

    graph = ConstraintGraph()

    # 按医嘱分组变量
    order_vars = {}
    for item in schedule:
        order_id = item.get("order_id")
        if order_id not in order_vars:
            order_vars[order_id] = []
        var = ExecutionVariable(
            order_id=order_id,
            patient_id=item.get("patient_id", ""),
            nurse_id=item.get("nurse_id", ""),
            day_index=item.get("day_index", 0),
            shift_type=item.get("shift_type", ""),
            execution_index=0,
        )
        order_vars[order_id].append(var)

    # 添加执行间隔约束
    order_intervals = {o.id: o.interval_hours for o in orders if hasattr(o, 'interval_hours')}
    for order_id, vars_list in order_vars.items():
        sorted_vars = sorted(vars_list, key=lambda v: v.day_index)
        interval_hours = order_intervals.get(order_id, 8.0)

        for i in range(len(sorted_vars) - 1):
            var1 = sorted_vars[i]
            var2 = sorted_vars[i + 1]
            if var1.day_index == var2.day_index:
                graph.add_binary_constraint(
                    var1, var2,
                    ConstraintType.HARD_MIN_INTERVAL,
                    params={"min_interval_minutes": int(interval_hours * 60) - 15}
                )

    # 添加互斥约束
    nurse_shift_vars = {}
    for item in schedule:
        key = (item.get("nurse_id"), item.get("day_index"), item.get("shift_type"))
        if key not in nurse_shift_vars:
            nurse_shift_vars[key] = []
        nurse_shift_vars[key].append(item)

    return graph


def validate_schedule(
    schedule_path: str,
    data_path: Optional[str] = None,
    shift_config_path: Optional[str] = None,
    max_tasks_per_shift: int = 8,
) -> ValidationResult:
    """验证排班结果.

    Args:
        schedule_path: 排班文件路径（JSON或CSV）
        data_path: 包含医嘱和护士数据的文件路径（JSON）
        shift_config_path: 班次配置文件路径（YAML）
        max_tasks_per_shift: 单班次最大任务数

    Returns:
        ValidationResult: 验证结果
    """
    # 加载排班数据
    schedule_file = Path(schedule_path)
    if schedule_file.suffix.lower() == ".json":
        schedule_data = load_schedule_from_json(schedule_path)
        schedule = schedule_data.get("schedule", [])
    elif schedule_file.suffix.lower() == ".csv":
        schedule = load_schedule_from_csv(schedule_path)
    else:
        raise ValueError(f"不支持的文件格式: {schedule_file.suffix}")

    # 加载医嘱和护士数据
    orders = []
    nurses = []
    if data_path:
        orders, nurses = load_orders_and_nurses_from_json(data_path)

    # 加载班次配置
    shifts = load_shifts_from_config(shift_config_path)

    # 重建约束图
    constraint_graph = rebuild_constraint_graph(schedule, orders)

    # 执行验证
    result = validate_solution(
        schedule=schedule,
        constraint_graph=constraint_graph,
        orders=orders if orders else None,
        nurses=nurses if nurses else None,
        shifts=shifts if shifts else None,
        max_tasks_per_shift=max_tasks_per_shift,
    )

    return result


def print_validation_report(result: ValidationResult, verbose: bool = False):
    """打印验证报告.

    Args:
        result: 验证结果
        verbose: 是否详细输出
    """
    console.print()

    # 总体状态
    if result.is_valid:
        console.print(Panel.fit(
            "[green]✓ 验证通过：所有硬约束均满足[/green]",
            title="验证结果",
            border_style="green",
        ))
    else:
        console.print(Panel.fit(
            "[red]✗ 验证失败：存在硬约束违反[/red]",
            title="验证结果",
            border_style="red",
        ))

    console.print()

    # 统计信息
    if result.statistics:
        stats_table = Table(title="统计信息", show_header=True, header_style="bold cyan")
        stats_table.add_column("指标", style="cyan")
        stats_table.add_column("值", justify="right", style="white")

        stats = result.statistics
        stats_table.add_row("总任务数", str(stats.get("total_tasks", 0)))
        stats_table.add_row("护士数", str(stats.get("unique_nurses", 0)))
        stats_table.add_row("医嘱数", str(stats.get("unique_orders", 0)))
        stats_table.add_row("硬约束违规", str(stats.get("hard_violations", 0)))
        stats_table.add_row("软约束违规", str(stats.get("soft_violations", 0)))

        console.print(stats_table)
        console.print()

    # 硬约束违反
    if result.hard_constraint_violations:
        console.print(Panel.fit(
            f"[red]硬约束违反 ({len(result.hard_constraint_violations)} 项)[/red]",
            title="硬约束违规",
            border_style="red",
        ))

        violation_tree = Tree("[red]违规详情[/red]")
        for i, v in enumerate(result.hard_constraint_violations, 1):
            violation_tree.add(f"[red]#{i}:[/red] {v}")

        console.print(violation_tree)
        console.print()

    # 软约束违反
    if result.soft_constraint_violations:
        console.print(Panel.fit(
            f"[yellow]软约束违反 ({len(result.soft_constraint_violations)} 项)[/yellow]",
            title="软约束违规",
            border_style="yellow",
        ))

        violation_tree = Tree("[yellow]违规详情[/yellow]")
        for i, v in enumerate(result.soft_constraint_violations, 1):
            violation_tree.add(f"[yellow]#{i}:[/yellow] {v}")

        console.print(violation_tree)
        console.print()

    # 警告
    if result.warnings:
        console.print(Panel.fit(
            f"[yellow]警告 ({len(result.warnings)} 项)[/yellow]",
            title="警告",
            border_style="yellow",
        ))

        warning_tree = Tree("[yellow]警告详情[/yellow]")
        for i, w in enumerate(result.warnings, 1):
            warning_tree.add(f"[yellow]#{i}:[/yellow] {w}")

        console.print(warning_tree)
        console.print()

    # 详细文本报告
    if verbose:
        console.print("[cyan]详细报告:[/cyan]")
        console.print(generate_validation_report(result))


@click.command()
@click.option(
    "--schedule", "-s",
    required=True,
    type=click.Path(exists=True),
    help="排班文件路径（JSON或CSV格式）"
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
    "--max-tasks", "-m",
    default=8,
    type=int,
    help="单班次最大任务数（默认8）"
)
@click.option(
    "--output", "-o",
    default=None,
    type=click.Path(),
    help="验证报告输出文件路径"
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    help="详细输出"
)
def validate(schedule, data, shift_config, max_tasks, output, verbose):
    """验证排班约束满足情况

    加载已有的排班结果（JSON或CSV格式），验证是否满足所有硬约束和软约束，
    输出验证报告。

    示例:

        nursing-schedule validate --schedule schedule.json

        nursing-schedule validate -s schedule.json -d data.json -v
    """
    if verbose:
        logging.basicConfig(level=logging.INFO)

    try:
        result = validate_schedule(
            schedule_path=schedule,
            data_path=data,
            shift_config_path=shift_config,
            max_tasks_per_shift=max_tasks,
        )

        print_validation_report(result, verbose=verbose)

        # 输出到文件
        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(generate_validation_report(result))
            console.print()
            console.print(f"[green]验证报告已保存到: {output}[/green]")

        # 如果验证失败，返回非零退出码
        if not result.is_valid:
            raise click.Abort()

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise click.Abort()