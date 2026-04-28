"""CLI schedule-inspector command - 分析排班结果统计信息."""

import json
import logging
import statistics
from collections import defaultdict
from datetime import time
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree

console = Console()
logger = logging.getLogger(__name__)


def load_schedule_from_json(file_path: str) -> dict:
    """从JSON文件加载排班数据.

    Args:
        file_path: JSON文件路径

    Returns:
        dict: 包含 schedule, nurses, orders 等的字典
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


def load_nurses_from_json(file_path: str) -> dict:
    """从JSON文件加载护士数据.

    Args:
        file_path: JSON文件路径

    Returns:
        dict: 护士ID到护士信息的映射
    """
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    nurses_map = {}
    if isinstance(data, dict) and "nurses" in data:
        for nurse in data["nurses"]:
            nurses_map[nurse["id"]] = nurse
    elif isinstance(data, list):
        for nurse in data:
            nurses_map[nurse["id"]] = nurse
    return nurses_map


def load_orders_from_json(file_path: str) -> dict:
    """从JSON文件加载医嘱数据.

    Args:
        file_path: JSON文件路径

    Returns:
        dict: 医嘱ID到医嘱信息的映射
    """
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    orders_map = {}
    if isinstance(data, dict) and "orders" in data:
        for order in data["orders"]:
            orders_map[order["id"]] = order
    return orders_map


def determine_shift_type(exec_time_str: str, handover_points: list = None) -> str:
    """根据执行时间判断班次类型.

    Args:
        exec_time_str: 执行时间字符串 (HH:MM)
        handover_points: 交接时间点列表

    Returns:
        str: 班次类型 (day, evening, night)
    """
    parts = exec_time_str.split(":")
    hour = int(parts[0])

    # 8小时三班倒:
    # 夜班: 22:00-07:59
    # 白班: 08:00-15:59
    # 小夜: 16:00-21:59
    if hour >= 22 or hour < 8:
        return "night"
    elif hour >= 8 and hour < 16:
        return "day"
    else:
        return "evening"


def time_to_minutes(time_str: str) -> int:
    """将时间字符串转换为分钟数.

    Args:
        time_str: 时间字符串 (HH:MM)

    Returns:
        int: 分钟数
    """
    parts = time_str.split(":")
    hour = int(parts[0])
    minute = int(parts[1]) if len(parts) > 1 else 0
    return hour * 60 + minute


def calculate_interval_minutes(times: list[str]) -> list[int]:
    """计算相邻执行时间的间隔（分钟）.

    Args:
        times: 执行时间字符串列表（按时间顺序排列）

    Returns:
        list[int]: 间隔列表
    """
    if len(times) < 2:
        return []

    intervals = []
    for i in range(1, len(times)):
        t1_minutes = time_to_minutes(times[i - 1])
        t2_minutes = time_to_minutes(times[i])

        # 处理跨天情况：如果后一个时间比前一个时间小，说明跨越了午夜
        interval = t2_minutes - t1_minutes
        if interval < 0:
            interval += 24 * 60
        intervals.append(interval)
    return intervals


def analyze_nurse_task_distribution(schedule: list[dict]) -> dict:
    """分析每个护士的任务分布.

    Args:
        schedule: 排班列表

    Returns:
        dict: 护士任务分布统计
    """
    nurse_stats = defaultdict(lambda: {
        "total": 0,
        "by_day": defaultdict(int),
        "by_shift": defaultdict(int),
        "by_hour": defaultdict(int),
        "total_duration": 0,
        "orders": defaultdict(int),  # 每个护士执行的医嘱数
    })

    for item in schedule:
        nurse_id = item.get("nurse_id", "")
        if not nurse_id:
            continue

        day_index = item.get("day_index", 0)
        exec_time = item.get("execution_time", "00:00")
        shift_type = item.get("shift_type", "") or determine_shift_type(exec_time)
        duration = item.get("duration_minutes", 15)
        order_id = item.get("order_id", "")

        nurse_stats[nurse_id]["total"] += 1
        nurse_stats[nurse_id]["by_day"][day_index] += 1
        nurse_stats[nurse_id]["by_shift"][shift_type] += 1
        nurse_stats[nurse_id]["total_duration"] += duration
        nurse_stats[nurse_id]["orders"][order_id] += 1

        # 按小时统计
        hour = int(exec_time.split(":")[0])
        nurse_stats[nurse_id]["by_hour"][hour] += 1

    return dict(nurse_stats)


def calculate_workload_stats(nurse_stats: dict) -> dict:
    """计算工作负载统计信息.

    Args:
        nurse_stats: 护士任务分布统计

    Returns:
        dict: 工作负载统计
    """
    if not nurse_stats:
        return {}

    totals = [stats["total"] for stats in nurse_stats.values()]

    return {
        "mean": statistics.mean(totals) if totals else 0,
        "median": statistics.median(totals) if totals else 0,
        "stdev": statistics.stdev(totals) if len(totals) > 1 else 0,
        "min": min(totals) if totals else 0,
        "max": max(totals) if totals else 0,
    }


def detect_abnormal_tasks(
    schedule: list[dict],
    nurse_stats: dict,
    orders_map: dict,
    duration_threshold: int = 60,
    tasks_per_shift_threshold: int = 8,
) -> list[dict]:
    """检测异常任务.

    Args:
        schedule: 排班列表
        nurse_stats: 护士任务分布统计
        orders_map: 医嘱ID到医嘱信息的映射
        duration_threshold: 长任务阈值（分钟）
        tasks_per_shift_threshold: 每班次任务数阈值

    Returns:
        list[dict]: 异常任务列表
    """
    abnormal_tasks = []

    # 检测长任务
    for item in schedule:
        duration = item.get("duration_minutes", 15)
        if duration >= duration_threshold:
            abnormal_tasks.append({
                "type": "long_duration",
                "severity": "warning",
                "nurse_id": item.get("nurse_id", ""),
                "order_id": item.get("order_id", ""),
                "execution_time": item.get("execution_time", ""),
                "duration": duration,
                "description": f"任务执行时长{duration}分钟，可能需要拆分",
            })

    # 检测每班次任务过多
    for nurse_id, stats in nurse_stats.items():
        for shift_type, count in stats["by_shift"].items():
            if count > tasks_per_shift_threshold:
                abnormal_tasks.append({
                    "type": "overload",
                    "severity": "warning",
                    "nurse_id": nurse_id,
                    "shift_type": shift_type,
                    "count": count,
                    "threshold": tasks_per_shift_threshold,
                    "description": f"护士{nurse_id}在{shift_type}班次有{count}个任务，超过阈值{tasks_per_shift_threshold}",
                })

    # 检测夜间频繁任务（22:00-06:00视为夜间）
    for nurse_id, stats in nurse_stats.items():
        night_tasks = sum(count for hour, count in stats["by_hour"].items() if hour >= 22 or hour < 6)
        if night_tasks > 5:
            abnormal_tasks.append({
                "type": "night_frequency",
                "severity": "info",
                "nurse_id": nurse_id,
                "night_count": night_tasks,
                "description": f"护士{nurse_id}在夜间(22:00-06:00)有{night_tasks}个任务",
            })

    return abnormal_tasks


def generate_nurse_detail_table(
    nurse_stats: dict,
    nurses_map: dict,
    workload_stats: dict,
) -> Table:
    """生成护士详细统计表.

    Args:
        nurse_stats: 护士任务分布统计
        nurses_map: 护士ID到护士信息的映射
        workload_stats: 工作负载统计

    Returns:
        Table: Rich表格对象
    """
    table = Table(
        title="护士任务分布详情",
        show_header=True,
        header_style="bold cyan",
        show_lines=True,
    )

    table.add_column("护士ID", style="cyan", width=8)
    table.add_column("护士姓名", style="green", width=10)
    table.add_column("总任务", justify="right", style="yellow", width=6)
    table.add_column("白班", justify="right", style="yellow", width=6)
    table.add_column("小夜", justify="right", style="blue", width=5)
    table.add_column("大夜", justify="right", style="magenta", width=5)
    table.add_column("总时长(分钟)", justify="right", style="cyan", width=10)
    table.add_column("班次覆盖", style="white", width=12)
    table.add_column("异常", style="red", width=8)

    mean_tasks = workload_stats.get("mean", 0)

    for nurse_id, stats in sorted(nurse_stats.items()):
        nurse_name = nurses_map.get(nurse_id, {}).get("name", nurse_id) if nurses_map else nurse_id

        day_count = stats["by_shift"].get("day", 0)
        evening_count = stats["by_shift"].get("evening", 0)
        night_count = stats["by_shift"].get("night", 0)

        # 班次覆盖
        shifts = []
        if day_count > 0:
            shifts.append("白")
        if evening_count > 0:
            shifts.append("小")
        if night_count > 0:
            shifts.append("大")
        coverage = "/".join(shifts) if shifts else "无"

        # 检测异常
        anomalies = []
        if stats["total"] > mean_tasks * 1.5 and mean_tasks > 0:
            anomalies.append("过载")
        if night_count > 5:
            anomalies.append("夜频")
        anomaly_str = ", ".join(anomalies) if anomalies else "正常"

        table.add_row(
            nurse_id,
            nurse_name,
            str(stats["total"]),
            str(day_count),
            str(evening_count),
            str(night_count),
            str(stats["total_duration"]),
            coverage,
            anomaly_str,
        )

    return table


def generate_interval_stats_table(
    schedule: list[dict],
    orders_map: dict,
) -> Table:
    """生成执行间隔统计表.

    Args:
        schedule: 排班列表
        orders_map: 医嘱ID到医嘱信息的映射

    Returns:
        Table: Rich表格对象
    """
    # 按医嘱分组计算间隔
    order_times = defaultdict(list)
    for item in schedule:
        order_id = item.get("order_id", "")
        exec_time = item.get("execution_time", "")
        if order_id and exec_time:
            order_times[order_id].append(exec_time)

    table = Table(
        title="医嘱执行间隔统计",
        show_header=True,
        header_style="bold cyan",
        show_lines=True,
    )

    table.add_column("医嘱ID", style="cyan", width=10)
    table.add_column("药品", style="green", width=15)
    table.add_column("执行次数", justify="right", style="yellow", width=8)
    table.add_column("平均间隔(分钟)", justify="right", style="blue", width=12)
    table.add_column("间隔标准差", justify="right", style="magenta", width=10)
    table.add_column("最短间隔", justify="right", style="red", width=10)
    table.add_column("最长间隔", justify="right", style="cyan", width=10)

    for order_id, times in sorted(order_times.items()):
        if len(times) < 2:
            continue

        intervals = calculate_interval_minutes(times)
        if not intervals:
            continue

        drug_name = ""
        if orders_map and order_id in orders_map:
            drug_name = orders_map[order_id].get("drug_name", "")

        avg_interval = statistics.mean(intervals)
        stdev_interval = statistics.stdev(intervals) if len(intervals) > 1 else 0

        table.add_row(
            order_id,
            drug_name,
            str(len(times)),
            f"{avg_interval:.1f}",
            f"{stdev_interval:.1f}",
            str(min(intervals)),
            str(max(intervals)),
        )

    return table


def generate_overall_stats_panel(schedule: list[dict], nurse_stats: dict, workload_stats: dict) -> Panel:
    """生成总体统计面板.

    Args:
        schedule: 排班列表
        nurse_stats: 护士任务分布统计
        workload_stats: 工作负载统计

    Returns:
        Panel: Rich面板对象
    """
    total_tasks = len(schedule)
    total_nurses = len(nurse_stats)

    # 计算总天数
    days = set()
    for item in schedule:
        days.add(item.get("day_index", 0))
    total_days = len(days)

    # 计算班次分布
    shift_counts = defaultdict(int)
    for item in schedule:
        exec_time = item.get("execution_time", "00:00")
        shift_type = item.get("shift_type", "") or determine_shift_type(exec_time)
        shift_counts[shift_type] += 1

    # 计算总时长
    total_duration = sum(item.get("duration_minutes", 15) for item in schedule)

    stats_text = f"""
[cyan]总任务数:[/cyan] {total_tasks}
[cyan]护士数量:[/cyan] {total_nurses}
[cyan]排班天数:[/cyan] {total_days}
[cyan]总执行时长:[/cyan] {total_duration} 分钟

[yellow]工作负载统计:[/yellow]
  平均任务/护士: {workload_stats.get('mean', 0):.1f}
  中位数: {workload_stats.get('median', 0):.1f}
  标准差: {workload_stats.get('stdev', 0):.1f}
  最小: {workload_stats.get('min', 0)}
  最大: {workload_stats.get('max', 0)}

[yellow]班次分布:[/yellow]
  白班: {shift_counts.get('day', 0)} ({shift_counts.get('day', 0)*100//max(total_tasks, 1)}%)
  小夜: {shift_counts.get('evening', 0)} ({shift_counts.get('evening', 0)*100//max(total_tasks, 1)}%)
  大夜: {shift_counts.get('night', 0)} ({shift_counts.get('night', 0)*100//max(total_tasks, 1)}%)
"""

    return Panel.fit(
        stats_text.strip(),
        title="排班总体统计",
        border_style="cyan",
    )


def generate_abnormal_panel(abnormal_tasks: list[dict]) -> Optional[Panel]:
    """生成异常任务面板.

    Args:
        abnormal_tasks: 异常任务列表

    Returns:
        Optional[Panel]: Rich面板对象，如果没有异常则返回None
    """
    if not abnormal_tasks:
        return None

    tree = Tree("异常任务列表")

    # 按类型分组
    by_type = defaultdict(list)
    for task in abnormal_tasks:
        by_type[task["type"]].append(task)

    for task_type, tasks in by_type.items():
        type_label = {
            "long_duration": "长任务 (≥60分钟)",
            "overload": "超负荷 (每班次>8个)",
            "night_frequency": "夜间频繁 (>5个)",
        }.get(task_type, task_type)

        type_node = tree.add(f"[yellow]{type_label}[/yellow] ({len(tasks)}项)")

        for task in tasks:
            severity_color = {"warning": "red", "info": "blue"}.get(task["severity"], "white")
            desc = task.get("description", "")
            type_node.add(f"[{severity_color}]{desc}[/]")

    return Panel.fit(
        tree,
        title=f"异常检测结果 (共{len(abnormal_tasks)}项)",
        border_style="yellow",
    )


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
    help="包含护士和医嘱数据的文件路径（JSON格式）"
)
@click.option(
    "--duration-threshold", "-t",
    default=60,
    type=int,
    help="长任务阈值（分钟），默认60"
)
@click.option(
    "--shift-load-threshold", "-l",
    default=8,
    type=int,
    help="每班次任务数阈值，默认8"
)
@click.option(
    "--show-intervals/--no-intervals",
    default=False,
    help="显示医嘱执行间隔统计"
)
@click.option(
    "--show-abnormal/--no-abnormal",
    default=True,
    help="显示异常任务检测结果"
)
@click.option(
    "--output", "-o",
    default=None,
    type=click.Path(),
    help="输出报告到文件"
)
def schedule_inspector(
    schedule,
    data,
    duration_threshold,
    shift_load_threshold,
    show_intervals,
    show_abnormal,
    output,
):
    """排班结果统计分析

    读取排班结果文件，分析每个护士的任务分布、班次覆盖率、
    执行间隔统计，并检测异常任务。

    示例:

        nursing-schedule schedule-inspector -s schedule.json

        nursing-schedule schedule-inspector -s schedule.json -d data.json

        nursing-schedule schedule-inspector -s schedule.json --show-intervals

        nursing-schedule schedule-inspector -s schedule.json -o report.txt
    """
    try:
        # 加载排班数据
        schedule_file = Path(schedule)
        if schedule_file.suffix.lower() == ".json":
            schedule_data = load_schedule_from_json(schedule)
            raw_schedule = schedule_data.get("schedule", schedule_data.get("slots", []))
        elif schedule_file.suffix.lower() == ".csv":
            raw_schedule = load_schedule_from_csv(schedule)
        else:
            console.print(f"[red]不支持的文件格式: {schedule_file.suffix}[/red]")
            raise click.Abort()

        if not raw_schedule:
            console.print("[yellow]排班数据为空[/yellow]")
            return

        # 加载护士和医嘱数据
        nurses_map = {}
        orders_map = {}
        if data:
            nurses_map = load_nurses_from_json(data)
            orders_map = load_orders_from_json(data)

        # 分析护士任务分布
        nurse_stats = analyze_nurse_task_distribution(raw_schedule)

        # 计算工作负载统计
        workload_stats = calculate_workload_stats(nurse_stats)

        # 检测异常任务
        abnormal_tasks = []
        if show_abnormal:
            abnormal_tasks = detect_abnormal_tasks(
                raw_schedule,
                nurse_stats,
                orders_map,
                duration_threshold=duration_threshold,
                tasks_per_shift_threshold=shift_load_threshold,
            )

        # 构建报告
        report_parts = []

        # 总体统计面板
        overall_panel = generate_overall_stats_panel(raw_schedule, nurse_stats, workload_stats)
        report_parts.append(overall_panel)

        # 护士详细统计表
        nurse_table = generate_nurse_detail_table(nurse_stats, nurses_map, workload_stats)
        report_parts.append(nurse_table)

        # 执行间隔统计表
        if show_intervals:
            interval_table = generate_interval_stats_table(raw_schedule, orders_map)
            if interval_table.rows:
                report_parts.append(interval_table)

        # 异常任务面板
        if show_abnormal:
            abnormal_panel = generate_abnormal_panel(abnormal_tasks)
            if abnormal_panel:
                report_parts.append(abnormal_panel)

        # 输出报告
        console.print()

        for part in report_parts:
            console.print(part)
            console.print()

        # 输出到文件
        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write("=" * 60 + "\n")
                f.write("护理排班统计分析报告\n")
                f.write("=" * 60 + "\n\n")
                f.write(f"总任务数: {len(raw_schedule)}\n")
                f.write(f"护士数量: {len(nurse_stats)}\n")
                f.write(f"工作负载 - 平均: {workload_stats.get('mean', 0):.1f}, ")
                f.write(f"标准差: {workload_stats.get('stdev', 0):.1f}\n")
                f.write(f"异常任务数: {len(abnormal_tasks)}\n\n")

                f.write("护士任务分布:\n")
                for nurse_id, stats in sorted(nurse_stats.items()):
                    nurse_name = nurses_map.get(nurse_id, {}).get("name", nurse_id) if nurses_map else nurse_id
                    f.write(f"  {nurse_id}({nurse_name}): ")
                    f.write(f"总计{stats['total']}个, ")
                    f.write(f"白{stats['by_shift'].get('day', 0)}, ")
                    f.write(f"小夜{stats['by_shift'].get('evening', 0)}, ")
                    f.write(f"大夜{stats['by_shift'].get('night', 0)}\n")

                if abnormal_tasks:
                    f.write("\n异常任务:\n")
                    for task in abnormal_tasks:
                        f.write(f"  - {task.get('description', '')}\n")

            console.print(f"[green]报告已保存到: {output}[/green]")

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if logger.isEnabledFor(logging.DEBUG):
            import traceback
            console.print(traceback.format_exc())
        raise click.Abort()