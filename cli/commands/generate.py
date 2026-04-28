"""CLI generate command - 生成护理执行时间表."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

from data.simulator import Simulator
from data.shift_schedule import ShiftSchedule
from constraint_engine.variables import CSPModel, ExecutionVariable
from constraint_engine.graph import ConstraintGraph, ConstraintType
from constraint_engine.solver import NursingScheduleSolver
from constraint_engine.solution_validator import validate_solution

console = Console()
logger = logging.getLogger(__name__)


def create_csp_model(orders, nurses, days, shifts):
    """根据医嘱、护士、班次创建CSP模型.

    Args:
        orders: 医嘱列表
        nurses: 护士列表
        days: 天数
        shifts: 班次列表

    Returns:
        CSPModel: CSP模型
    """
    csp_model = CSPModel()
    shift_types = [s.type for s in shifts]

    for order in orders:
        # 计算该医嘱在给定天数内的执行次数
        executions_per_day = int(24 / order.interval_hours)
        total_executions = executions_per_day * days

        for day_idx in range(days):
            # 按班次分配执行次数
            for shift_type in shift_types:
                execs_in_shift = total_executions // days // len(shift_types)
                if shift_type == "day":
                    execs_in_shift = max(execs_in_shift, 1)

                for exec_idx in range(execs_in_shift):
                    # 轮转分配护士
                    nurse = nurses[hash((order.id, day_idx, shift_type, exec_idx)) % len(nurses)]

                    var = ExecutionVariable(
                        order_id=order.id,
                        patient_id=order.patient_id,
                        nurse_id=nurse.id,
                        day_index=day_idx,
                        shift_type=shift_type,
                        execution_index=exec_idx,
                    )
                    csp_model.add_variable(var)

                    # 设置默认域（班次范围内5分钟间隔）
                    shift = next((s for s in shifts if s.type == shift_type), None)
                    if shift:
                        domain = []
                        start_min = shift.start_time.hour * 60 + shift.start_time.minute
                        end_min = shift.handover_time.hour * 60 + shift.handover_time.minute
                        if end_min < start_min:
                            end_min += 24 * 60
                        for t in range(start_min, end_min, 5):
                            hour = (t // 60) % 24
                            minute = t % 60
                            from datetime import time
                            domain.append(time(hour, minute))
                        csp_model.set_domain(var, domain)

    return csp_model


def create_constraint_graph(csp_model, orders, shifts):
    """创建约束图.

    Args:
        csp_model: CSP模型
        orders: 医嘱列表
        shifts: 班次列表

    Returns:
        ConstraintGraph: 约束图
    """
    from constraint_engine.graph import ConstraintType

    graph = ConstraintGraph()

    # 按医嘱分组变量
    order_vars = {}
    for var in csp_model.variables:
        if var.order_id not in order_vars:
            order_vars[var.order_id] = []
        order_vars[var.order_id].append(var)

    # 添加执行间隔约束
    order_intervals = {o.id: o.interval_hours for o in orders}
    for order_id, vars_list in order_vars.items():
        sorted_vars = sorted(vars_list, key=lambda v: (v.day_index, v.execution_index))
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

    # 添加互斥约束（同一护士同一班次不能同时执行多个任务）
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

    return graph


def load_sample_data():
    """加载示例数据（用于 --dry-run 模式）.

    Returns:
        dict: 包含 schedule, nurses, patients, orders, shift_schedule 的字典
    """
    data_dir = Path(__file__).parent.parent.parent / "data" / "examples"

    # 加载排班结果
    schedule_path = data_dir / "sample_schedule_output.json"
    with open(schedule_path, "r", encoding="utf-8") as f:
        schedule_data = json.load(f)

    # 加载护士数据
    nurses_path = data_dir / "sample_nurses.json"
    with open(nurses_path, "r", encoding="utf-8") as f:
        nurses_data = json.load(f)

    # 加载患者数据
    patients_path = data_dir / "sample_patients.json"
    with open(patients_path, "r", encoding="utf-8") as f:
        patients_data = json.load(f)

    # 加载医嘱数据
    orders_path = data_dir / "sample_orders.json"
    with open(orders_path, "r", encoding="utf-8") as f:
        orders_data = json.load(f)

    # 加载班次配置
    shift_config_path = data_dir / "sample_shift_config.yaml"
    import yaml
    with open(shift_config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    from datetime import time as time_cls
    from data.shift_schedule import Shift, ShiftSchedule

    shifts = []
    for s in config.get("shifts", []):
        shift = Shift(
            type=s["type"],
            start_time=time_cls(*[int(x) for x in s["start_time"].split(":")]),
            end_time=time_cls(*[int(x) for x in s["end_time"].split(":")]),
            handover_time=time_cls(*[int(x) for x in s["handover_time"].split(":")]),
        )
        shifts.append(shift)
    shift_schedule = ShiftSchedule(name=config.get("name", "示例"), shifts=shifts)

    return {
        "schedule": schedule_data.get("slots", []),
        "nurses": nurses_data,
        "patients": patients_data,
        "orders": orders_data,
        "shift_schedule": shift_schedule,
        "stats": schedule_data.get("statistics", {}),
    }


def generate_schedule(
    n_patients: int,
    nurses_per_station: int,
    days: int,
    shift_config_path: Optional[str],
    timeout_seconds: int = 60,
) -> dict:
    """生成护理执行时间表.

    Args:
        n_patients: 患者数量
        nurses_per_station: 每个病区护士数量
        days: 模拟天数
        shift_config_path: 班次配置文件路径
        timeout_seconds: 求解超时时间

    Returns:
        dict: 生成结果，包含 schedule, stats, validation 等
    """
    # 生成模拟数据
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task("[cyan]生成模拟数据...", total=None)
        sim = Simulator(n_patients=n_patients, nurses_per_station=nurses_per_station, days=days)
        sim.generate_all()

    stations = sim.stations
    nurses = sim.nurses
    patients = sim.patients
    orders = sim.orders

    # 获取班次配置
    if shift_config_path and Path(shift_config_path).exists():
        import yaml
        with open(shift_config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        # 解析配置创建 ShiftSchedule
        from datetime import time as time_cls
        shifts = []
        for s in config.get("shifts", []):
            shift = Shift(
                type=s["type"],
                start_time=time_cls(*[int(x) for x in s["start_time"].split(":")]),
                end_time=time_cls(*[int(x) for x in s["end_time"].split(":")]),
                handover_time=time_cls(*[int(x) for x in s["handover_time"].split(":")]),
            )
            shifts.append(shift)
        shift_schedule = ShiftSchedule(name=config.get("name", "自定义"), shifts=shifts)
    else:
        shift_schedule = ShiftSchedule.create_8h_three_shift()
        shifts = shift_schedule.shifts

    # 创建CSP模型
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task("[cyan]构建CSP模型...", total=None)
        csp_model = create_csp_model(orders, nurses, days, shifts)

    # 创建约束图
    progress.add_task("[cyan]构建约束图...", total=None)
    constraint_graph = create_constraint_graph(csp_model, orders, shifts)

    # 构建并求解
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task("[cyan]求解中（可能需要几分钟）...", total=None)
        solver = NursingScheduleSolver(csp_model, constraint_graph)
        solver.build_cp_model(orders, nurses, shifts, shift_schedule.handover_points)
        cp_solver, solve_status = solver.solve(timeout_seconds=timeout_seconds)
        result = solver.extract_solution(cp_solver, solve_status)

    # 验证结果
    validation_result = None
    if result.success:
        progress.add_task("[cyan]验证排班结果...", total=None)
        validation_result = validate_solution(
            result.schedule,
            constraint_graph,
            orders=orders,
            nurses=nurses,
            shifts=shifts,
        )

    # 统计信息
    stats = {
        "n_stations": len(stations),
        "n_nurses": len(nurses),
        "n_patients": len(patients),
        "n_orders": len(orders),
        "n_schedule_items": len(result.schedule) if result.schedule else 0,
        "solver_status": result.solver_stats.get("status", "UNKNOWN") if result.solver_stats else "UNKNOWN",
        "num_booleans": result.solver_stats.get("num_booleans", 0) if result.solver_stats else 0,
        "num_conflicts": result.solver_stats.get("num_conflicts", 0) if result.solver_stats else 0,
    }

    return {
        "success": result.success,
        "schedule": result.schedule,
        "stats": stats,
        "validation": validation_result,
        "conflict_report": result.conflict_report,
        "stations": stations,
        "nurses": nurses,
        "patients": patients,
        "orders": orders,
        "shift_schedule": shift_schedule,
    }


def print_report(result: dict, output_path: Optional[str] = None):
    """打印生成报告.

    Args:
        result: 生成结果
        output_path: 输出文件路径
    """
    console.print()
    if result["success"]:
        console.print(Panel.fit(
            "[green]✓ 排班生成成功！[/green]",
            title="完成",
            border_style="green",
        ))
    else:
        console.print(Panel.fit(
            "[red]✗ 排班生成失败（无解）[/red]",
            title="失败",
            border_style="red",
        ))

    # 统计信息表
    stats_table = Table(title="统计信息", show_header=True, header_style="bold cyan")
    stats_table.add_column("指标", style="cyan")
    stats_table.add_column("值", justify="right", style="white")

    stats = result["stats"]
    stats_table.add_row("病区数", str(stats["n_stations"]))
    stats_table.add_row("护士数", str(stats["n_nurses"]))
    stats_table.add_row("患者数", str(stats["n_patients"]))
    stats_table.add_row("医嘱数", str(stats["n_orders"]))
    stats_table.add_row("排班条目数", str(stats["n_schedule_items"]))
    stats_table.add_row("求解状态", stats["solver_status"])

    console.print(stats_table)
    console.print()

    # 验证结果
    if result["validation"]:
        validation = result["validation"]
        if validation.is_valid:
            console.print(Panel.fit(
                "[green]✓ 排班验证通过[/green]",
                title="验证结果",
                border_style="green",
            ))
        else:
            n_violations = len(validation.hard_constraint_violations)
            console.print(Panel.fit(
                f"[yellow]⚠ 排班验证未完全通过 ({n_violations} 项违规)[/yellow]",
                title="验证结果",
                border_style="yellow",
            ))
            console.print()

            violation_table = Table(title="违规详情", show_header=True, header_style="bold yellow")
            violation_table.add_column("违规说明", style="yellow")
            for v in validation.hard_constraint_violations[:10]:
                violation_table.add_row(v)
            console.print(violation_table)

    # 冲突报告
    if result["conflict_report"]:
        console.print()
        console.print(Panel.fit(
            "[red]冲突分析报告[/red]",
            title="冲突",
            border_style="red",
        ))
        report = result["conflict_report"]
        console.print(f"状态: {report.get('status', 'UNKNOWN')}")
        console.print(f"变量数: {report.get('statistics', {}).get('num_variables', 0)}")
        console.print(f"冲突数: {report.get('statistics', {}).get('num_conflicts', 0)}")
        console.print()
        console.print("可能原因:")
        for hint in report.get("constraints", []):
            console.print(f"  {hint}")

    # 保存到文件
    if output_path and result["success"]:
        output_data = {
            "generated_at": datetime.now().isoformat(),
            "stats": result["stats"],
            "schedule": result["schedule"],
            "shift_schedule": result["shift_schedule"].to_dict(),
        }
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2, default=str)
        console.print()
        console.print(f"[green]排班结果已保存到: {output_path}[/green]")


@click.command()
@click.option("--patients", "-p", default=100, help="患者数量（默认100）")
@click.option("--nurses-per-station", "-n", default=6, help="每个病区护士数量（默认6）")
@click.option("--days", "-d", default=30, help="模拟天数（默认30）")
@click.option("--shift-config", "-s", default=None, help="班次配置文件路径（YAML）")
@click.option("--output", "-o", default=None, help="输出文件路径（JSON）")
@click.option("--timeout", "-t", default=60, help="求解超时时间（秒，默认60）")
@click.option("--verbose", "-v", is_flag=True, help="详细输出")
@click.option("--dry-run", is_flag=True, help="使用示例数据进行快速验证，不调用约束求解器")
def generate(patients, nurses_per_station, days, shift_config, output, timeout, verbose, dry_run):
    """生成护理执行时间表

    使用约束求解器自动生成符合交班习惯的护理执行时间表。
    默认配置：8小时三班倒（白班08:00-16:00，小夜班16:00-24:00，大夜班24:00-08:00）。
    """
    if verbose:
        logging.basicConfig(level=logging.INFO)

    try:
        if dry_run:
            result = load_sample_data()
            result["success"] = True
            result["validation"] = None
            result["conflict_report"] = None
            result["stats"] = {
                "mode": "dry-run",
                "n_stations": 1,
                "n_nurses": len(result["nurses"]),
                "n_patients": len(result["patients"]),
                "n_orders": len(result["orders"]),
                "n_schedule_items": len(result["schedule"]),
                "solver_status": "N/A (dry-run)",
            }
            console.print(Panel.fit(
                "[cyan]dry-run 模式：已加载示例数据[/cyan]",
                title="提示",
                border_style="cyan",
            ))
            print_report(result, output)
            return

        result = generate_schedule(
            n_patients=patients,
            nurses_per_station=nurses_per_station,
            days=days,
            shift_config_path=shift_config,
            timeout_seconds=timeout,
        )
        print_report(result, output)
        if not result["success"]:
            raise click.Abort()
    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise click.Abort()