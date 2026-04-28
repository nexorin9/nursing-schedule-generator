"""CLI show-schedule command - 展示排班时间表."""

import json
import logging
from datetime import datetime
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
    data = load_schedule_from_json(file_path)
    nurses_map = {}
    if "nurses" in data:
        for nurse in data["nurses"]:
            nurses_map[nurse["id"]] = nurse
    return nurses_map


def load_orders_from_json(file_path: str) -> dict:
    """从JSON文件加载医嘱数据.

    Args:
        file_path: JSON文件路径

    Returns:
        dict: 医嘱ID到医嘱信息的映射
    """
    data = load_schedule_from_json(file_path)
    orders_map = {}
    if "orders" in data:
        for order in data["orders"]:
            orders_map[order["id"]] = order
    return orders_map


def filter_schedule(
    schedule: list[dict],
    nurse_id: Optional[str] = None,
    patient_id: Optional[str] = None,
    day_index: Optional[int] = None,
    shift_type: Optional[str] = None,
) -> list[dict]:
    """过滤排班数据.

    Args:
        schedule: 排班列表
        nurse_id: 护士ID
        patient_id: 患者ID
        day_index: 天索引
        shift_type: 班次类型

    Returns:
        list[dict]: 过滤后的排班列表
    """
    filtered = schedule

    if nurse_id:
        filtered = [s for s in filtered if s.get("nurse_id") == nurse_id]

    if patient_id:
        filtered = [s for s in filtered if s.get("patient_id") == patient_id]

    if day_index is not None:
        filtered = [s for s in filtered if s.get("day_index") == day_index]

    if shift_type:
        filtered = [s for s in filtered if s.get("shift_type") == shift_type]

    return filtered


def sort_schedule(
    schedule: list[dict],
    sort_by: str = "time",
) -> list[dict]:
    """排序排班数据.

    Args:
        schedule: 排班列表
        sort_by: 排序方式 (time, nurse, patient, day)

    Returns:
        list[dict]: 排序后的排班列表
    """
    if sort_by == "time":
        # 按时间排序（先day_index，再execution_time）
        def time_key(s):
            time_str = s.get("execution_time", "00:00")
            parts = time_str.split(":")
            hour = int(parts[0])
            minute = int(parts[1]) if len(parts) > 1 else 0
            return (s.get("day_index", 0), hour * 60 + minute)
        return sorted(schedule, key=time_key)

    elif sort_by == "nurse":
        # 按护士ID排序
        return sorted(schedule, key=lambda s: (s.get("nurse_id", ""), s.get("day_index", 0), s.get("execution_time", "")))

    elif sort_by == "patient":
        # 按患者ID排序
        return sorted(schedule, key=lambda s: (s.get("patient_id", ""), s.get("day_index", 0), s.get("execution_time", "")))

    elif sort_by == "day":
        # 按天排序
        return sorted(schedule, key=lambda s: (s.get("day_index", 0), s.get("execution_time", "")))

    return schedule


def display_schedule_table(
    schedule: list[dict],
    nurses_map: Optional[dict] = None,
    orders_map: Optional[dict] = None,
    sort_by: str = "time",
    limit: Optional[int] = None,
) -> Table:
    """生成排班表格.

    Args:
        schedule: 排班列表
        nurses_map: 护士ID到护士信息的映射
        orders_map: 医嘱ID到医嘱信息的映射
        sort_by: 排序方式
        limit: 最多显示的行数

    Returns:
        Table: Rich表格对象
    """
    # 排序
    sorted_schedule = sort_schedule(schedule, sort_by)

    # 限制行数
    if limit and limit > 0:
        sorted_schedule = sorted_schedule[:limit]

    # 创建表格
    table = Table(
        title=f"排班时间表 (共 {len(schedule)} 条记录)",
        show_header=True,
        header_style="bold cyan",
        show_lines=True,
    )

    table.add_column("序号", justify="right", style="cyan", width=4)
    table.add_column("日期", style="white", width=6)
    table.add_column("时间", style="yellow", width=6)
    table.add_column("班次", style="magenta", width=8)
    table.add_column("护士", style="green", width=10)
    table.add_column("患者", style="blue", width=8)
    table.add_column("医嘱", style="red", width=12)
    table.add_column("药品", style="white", width=15)
    table.add_column("时长", justify="right", style="cyan", width=5)

    SHIFT_COLORS = {
        "day": "[yellow]",
        "evening": "[blue]",
        "night": "[magenta]",
    }

    for i, item in enumerate(sorted_schedule, 1):
        day_idx = item.get("day_index", 0)
        exec_time = item.get("execution_time", "00:00")
        shift_type = item.get("shift_type", "")
        nurse_id = item.get("nurse_id", "")
        patient_id = item.get("patient_id", "")
        order_id = item.get("order_id", "")
        duration = item.get("duration_minutes", 15)

        # 获取护士和患者名称
        nurse_name = nurse_id
        if nurses_map and nurse_id in nurses_map:
            nurse_name = nurses_map[nurse_id].get("name", nurse_id)

        patient_name = patient_id
        # 医嘱信息
        drug_name = ""
        if orders_map and order_id in orders_map:
            drug_name = orders_map[order_id].get("drug_name", "")

        # 班次颜色
        shift_color = SHIFT_COLORS.get(shift_type, "")
        shift_display = f"{shift_color}{shift_type}[/]"

        # 日期显示
        day_display = f"第{day_idx}天"

        table.add_row(
            str(i),
            day_display,
            exec_time,
            shift_display,
            nurse_name,
            patient_id,
            order_id,
            drug_name,
            f"{duration}分钟",
        )

    return table


def display_nurse_summary(schedule: list[dict], nurses_map: Optional[dict] = None) -> Table:
    """生成护士任务汇总表.

    Args:
        schedule: 排班列表
        nurses_map: 护士ID到护士信息的映射

    Returns:
        Table: Rich表格对象
    """
    # 按护士分组统计
    nurse_stats = {}
    for item in schedule:
        nurse_id = item.get("nurse_id", "")
        if nurse_id not in nurse_stats:
            nurse_stats[nurse_id] = {
                "total": 0,
                "by_shift": {"day": 0, "evening": 0, "night": 0},
            }
        nurse_stats[nurse_id]["total"] += 1
        shift_type = item.get("shift_type", "")
        if shift_type in nurse_stats[nurse_id]["by_shift"]:
            nurse_stats[nurse_id]["by_shift"][shift_type] += 1

    # 创建表格
    table = Table(
        title="护士任务汇总",
        show_header=True,
        header_style="bold cyan",
        show_lines=True,
    )

    table.add_column("护士ID", style="cyan", width=10)
    table.add_column("护士姓名", style="green", width=10)
    table.add_column("总任务数", justify="right", style="yellow", width=8)
    table.add_column("白班", justify="right", style="yellow", width=6)
    table.add_column("小夜班", justify="right", style="blue", width=6)
    table.add_column("大夜班", justify="right", style="magenta", width=6)

    for nurse_id, stats in sorted(nurse_stats.items()):
        nurse_name = nurse_id
        if nurses_map and nurse_id in nurses_map:
            nurse_name = nurses_map[nurse_id].get("name", nurse_id)

        table.add_row(
            nurse_id,
            nurse_name,
            str(stats["total"]),
            str(stats["by_shift"].get("day", 0)),
            str(stats["by_shift"].get("evening", 0)),
            str(stats["by_shift"].get("night", 0)),
        )

    return table


def display_shift_timeline(
    schedule: list[dict],
    nurses_map: Optional[dict] = None,
    day_index: int = 0,
) -> Tree:
    """生成班次时间线视图.

    Args:
        schedule: 排班列表
        nurses_map: 护士ID到护士信息的映射
        day_index: 天索引

    Returns:
        Tree: Rich树形结构
    """
    # 筛选指定天的数据
    day_schedule = [s for s in schedule if s.get("day_index") == day_index]
    sorted_schedule = sort_schedule(day_schedule, "time")

    tree = Tree(f"📅 第 {day_index} 天 排班时间线")

    # 按时间分组显示
    current_hour = -1
    hour_node = None

    for item in sorted_schedule:
        exec_time = item.get("execution_time", "00:00")
        parts = exec_time.split(":")
        hour = int(parts[0])
        minute = parts[1] if len(parts) > 1 else "00"

        if hour != current_hour:
            current_hour = hour
            hour_node = tree.add(f"[bold cyan]{hour:02d}:00 - {hour:02d}:59[/bold cyan]")

        nurse_id = item.get("nurse_id", "")
        nurse_name = nurse_id
        if nurses_map and nurse_id in nurses_map:
            nurse_name = nurses_map[nurse_id].get("name", nurse_id)

        patient_id = item.get("patient_id", "")
        order_id = item.get("order_id", "")
        shift_type = item.get("shift_type", "")
        duration = item.get("duration_minutes", 15)

        # 班次emoji
        shift_emoji = {"day": "☀️", "evening": "🌙", "night": "🌛"}.get(shift_type, "⏰")

        item_str = f"{shift_emoji} [{exec_time}] {nurse_name}({nurse_id}) → {patient_id} #{order_id} ({duration}分钟)"
        hour_node.add(item_str)

    return tree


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
    "--sort-by", "-b",
    default="time",
    type=click.Choice(["time", "nurse", "patient", "day"], case_sensitive=False),
    help="排序方式（默认按时间）"
)
@click.option(
    "--nurse", "-n",
    default=None,
    help="筛选指定护士ID"
)
@click.option(
    "--patient", "-p",
    default=None,
    help="筛选指定患者ID"
)
@click.option(
    "--day", "-D",
    default=None,
    type=int,
    help="筛选指定天索引"
)
@click.option(
    "--shift", "-S",
    default=None,
    type=click.Choice(["day", "evening", "night"], case_sensitive=False),
    help="筛选指定班次类型"
)
@click.option(
    "--limit", "-l",
    default=None,
    type=int,
    help="限制显示行数"
)
@click.option(
    "--summary/--no-summary",
    default=False,
    help="显示护士任务汇总"
)
@click.option(
    "--timeline/--no-timeline",
    default=False,
    help="显示班次时间线视图"
)
@click.option(
    "--timeline-day",
    default=0,
    type=int,
    help="时间线显示的天索引（默认0）"
)
def show_schedule(
    schedule,
    data,
    sort_by,
    nurse,
    patient,
    day,
    shift,
    limit,
    summary,
    timeline,
    timeline_day,
):
    """展示排班时间表

    读取排班结果文件（JSON或CSV格式），以彩色表格形式展示排班信息，
    支持排序、筛选、汇总和时间线视图。

    示例:

        nursing-schedule show-schedule -s schedule.json

        nursing-schedule show-schedule -s schedule.json --sort-by nurse

        nursing-schedule show-schedule -s schedule.json -n N001 -D 0

        nursing-schedule show-schedule -s schedule.json --summary

        nursing-schedule show-schedule -s schedule.json --timeline --timeline-day 0
    """
    try:
        # 加载排班数据
        schedule_file = Path(schedule)
        if schedule_file.suffix.lower() == ".json":
            schedule_data = load_schedule_from_json(schedule)
            raw_schedule = schedule_data.get("schedule", [])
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

        # 筛选
        filtered_schedule = filter_schedule(
            raw_schedule,
            nurse_id=nurse,
            patient_id=patient,
            day_index=day,
            shift_type=shift,
        )

        console.print()

        # 显示筛选条件
        filter_info = []
        if nurse:
            filter_info.append(f"护士={nurse}")
        if patient:
            filter_info.append(f"患者={patient}")
        if day is not None:
            filter_info.append(f"第{day}天")
        if shift:
            filter_info.append(f"班次={shift}")

        if filter_info:
            console.print(Panel.fit(
                f"[cyan]筛选条件: {', '.join(filter_info)}[/cyan]",
                title="信息",
                border_style="cyan",
            ))
            console.print()

        # 显示汇总
        if summary:
            summary_table = display_nurse_summary(filtered_schedule, nurses_map)
            console.print(summary_table)
            console.print()

        # 显示时间线
        if timeline:
            tree = display_shift_timeline(filtered_schedule, nurses_map, timeline_day)
            console.print(tree)
            console.print()

        # 显示表格
        if not timeline:
            table = display_schedule_table(
                filtered_schedule,
                nurses_map=nurses_map,
                orders_map=orders_map,
                sort_by=sort_by,
                limit=limit,
            )
            console.print(table)
            console.print()

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if logger.isEnabledFor(logging.DEBUG):
            import traceback
            console.print(traceback.format_exc())
        raise click.Abort()