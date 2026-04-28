"""CLI export-csv command - 导出排班数据为CSV格式."""

import csv
import json
import logging
from pathlib import Path
from typing import Optional

import click
from rich.console import Console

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


def generate_csv(
    schedule: list[dict],
    output_path: str,
    nurses_map: Optional[dict] = None,
    orders_map: Optional[dict] = None,
    include_header: bool = True,
) -> int:
    """生成CSV格式的排班文件.

    Args:
        schedule: 排班列表
        output_path: 输出文件路径
        nurses_map: 护士ID到护士信息的映射（用于显示护士姓名）
        orders_map: 医嘱ID到医嘱信息的映射（用于显示药品名称等）
        include_header: 是否包含表头

    Returns:
        int: 写入的记录数
    """
    fieldnames = [
        "序号",
        "日期",
        "时间",
        "班次",
        "护士ID",
        "护士姓名",
        "患者ID",
        "医嘱ID",
        "药品名称",
        "执行时长(分钟)",
    ]

    # UTF-8 BOM 以便 Excel 打开
    with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)

        if include_header:
            writer.writeheader()

        for i, item in enumerate(schedule, 1):
            day_idx = item.get("day_index", 0)
            exec_time = item.get("execution_time", "00:00")
            shift_type = item.get("shift_type", "")
            nurse_id = item.get("nurse_id", "")
            patient_id = item.get("patient_id", "")
            order_id = item.get("order_id", "")
            duration = item.get("duration_minutes", 15)

            # 获取护士姓名
            nurse_name = nurse_id
            if nurses_map and nurse_id in nurses_map:
                nurse_name = nurses_map[nurse_id].get("name", nurse_id)

            # 获取药品名称
            drug_name = ""
            if orders_map and order_id in orders_map:
                drug_name = orders_map[order_id].get("drug_name", "")

            row = {
                "序号": i,
                "日期": f"第{day_idx}天",
                "时间": exec_time,
                "班次": shift_type,
                "护士ID": nurse_id,
                "护士姓名": nurse_name,
                "患者ID": patient_id,
                "医嘱ID": order_id,
                "药品名称": drug_name,
                "执行时长(分钟)": duration,
            }
            writer.writerow(row)

    return len(schedule)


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
    "--output", "-o",
    required=True,
    type=click.Path(),
    help="输出CSV文件路径"
)
@click.option(
    "--no-header",
    is_flag=True,
    default=False,
    help="不包含表头行"
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    default=False,
    help="显示详细信息"
)
def export_csv(schedule, data, output, no_header, verbose):
    """导出排班时间表为CSV格式

    读取排班结果文件（JSON或CSV格式），导出为CSV格式，
    包含患者ID、护士ID、医嘱ID、执行时间、持续时长等信息。
    支持通过 --data 参数加载护士和医嘱的详细信息。

    示例:

        nursing-schedule export-csv -s schedule.json -o output.csv

        nursing-schedule export-csv -s schedule.json -d data.json -o output.csv

        nursing-schedule export-csv -s schedule.json -o output.csv --no-header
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
            if verbose:
                console.print(f"[cyan]已加载 {len(nurses_map)} 名护士和 {len(orders_map)} 条医嘱数据[/cyan]")
        elif schedule_file.suffix.lower() == ".json":
            # 如果没有提供 --data，尝试从 schedule JSON 中提取
            nurses_map = load_nurses_from_json(schedule)
            orders_map = load_orders_from_json(schedule)
            if nurses_map or orders_map:
                if verbose:
                    console.print(f"[cyan]从排班文件中提取了 {len(nurses_map)} 名护士和 {len(orders_map)} 条医嘱数据[/cyan]")

        # 生成CSV
        if verbose:
            console.print(f"[cyan]正在导出 {len(raw_schedule)} 条记录到 {output}...[/cyan]")

        count = generate_csv(
            raw_schedule,
            output,
            nurses_map=nurses_map,
            orders_map=orders_map,
            include_header=not no_header,
        )

        console.print(f"[green]✓ 已导出 {count} 条记录到 {output}[/green]")

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise click.Abort()