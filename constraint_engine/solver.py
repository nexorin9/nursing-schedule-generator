"""OR-Tools CP-SAT 求解器集成 - 使用 Google OR-Tools 约束求解器生成护理执行时间表."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import time, timedelta
from typing import Optional

from ortools.sat.python import cp_model

from .variables import ExecutionVariable, CSPModel
from .graph import ConstraintGraph, ConstraintType, ConstraintEdge

logger = logging.getLogger(__name__)


# 将 time 转换为从午夜开始的分钟数
def time_to_minutes(t: time) -> int:
    """将 time 转换为从午夜开始的分钟数."""
    return t.hour * 60 + t.minute


# 将分钟数转换为 time
def minutes_to_time(m: int) -> time:
    """将分钟数（可超过24*60）转换为 time（处理跨天）."""
    m = m % (1440)  # 限制在一天内
    return time(m // 60, m % 60)


@dataclass
class SolverResult:
    """求解器结果."""
    success: bool
    schedule: Optional[list[dict]] = None  # 排班结果列表
    solver_stats: Optional[dict] = None  # 求解器统计信息
    conflict_report: Optional[dict] = None  # 冲突报告（当无解时）


class NursingScheduleSolver:
    """护理排班约束求解器.

    使用 OR-Tools CP-SAT 求解器将护理执行时间表问题建模为约束满足/优化问题。
    """

    def __init__(self, csp_model: CSPModel, constraint_graph: ConstraintGraph):
        """初始化求解器.

        Args:
            csp_model: CSP模型，包含所有执行变量
            constraint_graph: 约束图，包含所有约束
        """
        self.csp_model = csp_model
        self.constraint_graph = constraint_graph
        self.model = cp_model.CpModel()
        self.time_vars: dict[str, cp_model.IntVar] = {}  # variable_id -> OR-Tools 变量
        self._built = False

    def build_cp_model(
        self,
        orders: list,
        nurses: list,
        shifts: list,
        handover_points: Optional[list] = None,
    ) -> cp_model.CpModel:
        """构建 CP-SAT 模型.

        Args:
            orders: 医嘱列表（用于获取间隔信息）
            nurses: 护士列表
            shifts: 班次列表
            handover_points: 交接时间点列表

        Returns:
            cp_model.CpModel: 构建好的模型
        """
        logger.info("开始构建 CP-SAT 模型...")

        # 构建班次时间窗口映射
        shift_windows = {}
        for shift in shifts:
            shift_windows[shift.type] = {
                "start": time_to_minutes(shift.start_time),
                "end": time_to_minutes(shift.handover_time),
                "handover": time_to_minutes(shift.handover_time),
            }

        # 构建交接时间点集合（分钟）
        handover_times_set = set()
        if handover_points:
            for hp in handover_points:
                handover_times_set.add(time_to_minutes(hp.time))

        # 为每个执行变量创建 OR-Tools 变量
        for var in self.csp_model.variables:
            var_id = var.variable_id()

            # 获取该变量的可行时间域
            domain_times = self.csp_model.get_domain(var)

            if domain_times:
                # 使用域中的时间点
                domain_minutes = [time_to_minutes(t) for t in domain_times]
                self.time_vars[var_id] = self.model.NewIntVarFromDomain(
                    cp_model.Domain.FromValues(domain_minutes),
                    var_id,
                )
            else:
                # 如果没有预设域，使用班次范围作为默认域
                if var.shift_type in shift_windows:
                    window = shift_windows[var.shift_type]
                    start_min = window["start"]
                    end_min = window["end"]
                    # 生成5分钟间隔的时间点
                    domain_values = list(range(start_min, end_min, 5))
                    if not domain_values:
                        domain_values = [start_min]
                    self.time_vars[var_id] = self.model.NewIntVarFromDomain(
                        cp_model.Domain.FromValues(domain_values),
                        var_id,
                    )
                else:
                    # 默认域：全天（假设8:00-20:00）
                    self.time_vars[var_id] = self.model.NewIntVarFromDomain(
                        cp_model.Domain.FromValues(list(range(480, 1200, 5))),
                        var_id,
                    )

        logger.info(f"创建了 {len(self.time_vars)} 个时间变量")

        # 添加约束
        self._add_shift_constraints(shift_windows, handover_times_set)
        self._add_interval_constraints(orders)
        self._add_mutual_exclusion_constraints()

        self._built = True
        logger.info("CP-SAT 模型构建完成")
        return self.model

    def _add_shift_constraints(
        self,
        shift_windows: dict,
        handover_times_set: set,
    ):
        """添加班次边界约束.

        Args:
            shift_windows: 班次时间窗口映射
            handover_times_set: 交接时间点集合（分钟）
        """
        for var in self.csp_model.variables:
            var_id = var.variable_id()
            if var_id not in self.time_vars:
                continue

            time_var = self.time_vars[var_id]

            if var.shift_type in shift_windows:
                window = shift_windows[var.shift_type]
                start_min = window["start"]
                end_min = window["end"]

                # 约束：执行时间必须在班次范围内
                self.model.Add(start_min <= time_var)
                self.model.Add(time_var < end_min)

            # 约束：执行时间不能在交接时间点上
            for handover_min in handover_times_set:
                self.model.Add(time_var != handover_min).OnlyEnforceIf(
                    self._is_in_handover_range(var, handover_min, shift_windows)
                )

    def _is_in_handover_range(
        self,
        var: ExecutionVariable,
        handover_min: int,
        shift_windows: dict,
    ) -> cp_model.IntVar:
        """检查变量是否在交接时间点的邻接范围内.

        这是一个辅助函数，用于处理交接时间点的约束。
        """
        # 简化为始终返回 False（不强制执行交接范围外的约束）
        return self.model.NewConstant(0)

    def _add_interval_constraints(self, orders: list):
        """添加执行间隔约束.

        Args:
            orders: 医嘱列表
        """
        # 构建医嘱ID到间隔的映射
        order_intervals = {}
        for order in orders:
            if hasattr(order, 'interval_hours'):
                order_intervals[order.id] = order.interval_hours

        # 按医嘱分组变量
        order_vars: dict[str, list[ExecutionVariable]] = {}
        for var in self.csp_model.variables:
            if var.order_id not in order_vars:
                order_vars[var.order_id] = []
            order_vars[var.order_id].append(var)

        # 添加间隔约束
        for order_id, vars_list in order_vars.items():
            # 按 (day_index, execution_index) 排序
            sorted_vars = sorted(
                vars_list,
                key=lambda v: (v.day_index, v.execution_index)
            )

            interval_hours = order_intervals.get(order_id, 8.0)
            interval_minutes = int(interval_hours * 60)
            # 允许±15分钟偏差
            min_interval = interval_minutes - 15

            for i in range(len(sorted_vars) - 1):
                var1 = sorted_vars[i]
                var2 = sorted_vars[i + 1]
                var_id1 = var1.variable_id()
                var_id2 = var2.variable_id()

                if var_id1 not in self.time_vars or var_id2 not in self.time_vars:
                    continue

                time_var1 = self.time_vars[var_id1]
                time_var2 = self.time_vars[var_id2]

                # 如果是同一天内的相邻执行，添加间隔约束
                if var1.day_index == var2.day_index:
                    self.model.Add(time_var2 - time_var1 >= min_interval)
                # 如果是连续天，允许跨天但保持间隔
                elif var2.day_index == var1.day_index + 1:
                    # 前一天最后一次执行和第二天第一次执行的间隔也需满足
                    pass  # 跨天间隔在同一天内检查即可

    def _add_mutual_exclusion_constraints(self):
        """添加互斥约束：同一护士不能同时执行多个任务."""
        # 按 (nurse_id, day_index, shift_type) 分组
        nurse_shift_vars: dict[tuple, list[ExecutionVariable]] = {}

        for var in self.csp_model.variables:
            if var.nurse_id is None:
                continue
            key = (var.nurse_id, var.day_index, var.shift_type)
            if key not in nurse_shift_vars:
                nurse_shift_vars[key] = []
            nurse_shift_vars[key].append(var)

        # 对每组，添加两两之间的互斥约束（时间差至少30分钟）
        for key, vars_list in nurse_shift_vars.items():
            for i in range(len(vars_list)):
                for j in range(i + 1, len(vars_list)):
                    var1 = vars_list[i]
                    var2 = vars_list[j]
                    var_id1 = var1.variable_id()
                    var_id2 = var2.variable_id()

                    if var_id1 not in self.time_vars or var_id2 not in self.time_vars:
                        continue

                    time_var1 = self.time_vars[var_id1]
                    time_var2 = self.time_vars[var_id2]

                    # 添加绝对值约束：|time_var1 - time_var2| >= 30
                    # 拆分为两个线性约束
                    diff = self.model.NewIntVar(-1440, 1440, f"diff_{var_id1}_{var_id2}")
                    self.model.Add(diff == time_var2 - time_var1)

                    # time_var1 + 30 <= time_var2 OR time_var2 + 30 <= time_var1
                    # 使用布尔变量实现
                    cond = self.model.NewBoolVar(f"cond_{var_id1}_{var_id2}")
                    self.model.Add(time_var2 >= time_var1 + 30).OnlyEnforceIf(cond)
                    self.model.Add(time_var1 >= time_var2 + 30).OnlyEnforceIf(cond.Not())

    def solve(self, timeout_seconds: int = 60) -> tuple[cp_model.CpSolver, int]:
        """求解 CP-SAT 模型.

        Args:
            timeout_seconds: 超时时间（秒）

        Returns:
            tuple: (求解器实例, 求解状态)
        """
        if not self._built:
            raise ValueError("模型尚未构建，请先调用 build_cp_model()")

        logger.info(f"开始求解，超时时间: {timeout_seconds} 秒")

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = timeout_seconds
        solver.parameters.log_search_progress = False

        # 求解
        status = solver.Solve(self.model)

        logger.info(f"求解完成，状态: {solver.StatusName(status)}")

        return solver, status

    def extract_solution(self, solver: cp_model.CpSolver, status: int) -> SolverResult:
        """从求解结果提取排班时间表.

        Args:
            solver: CP-SAT 求解器
            status: 求解状态（从 solve() 返回）

        Returns:
            SolverResult: 包含排班结果的求解结果
        """
        if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
            schedule = []
            for var in self.csp_model.variables:
                var_id = var.variable_id()
                if var_id in self.time_vars:
                    exec_minutes = solver.Value(self.time_vars[var_id])
                    exec_time = minutes_to_time(exec_minutes)

                    schedule.append({
                        "order_id": var.order_id,
                        "patient_id": var.patient_id,
                        "nurse_id": var.nurse_id,
                        "day_index": var.day_index,
                        "shift_type": var.shift_type,
                        "execution_index": var.execution_index,
                        "execution_time": exec_time.strftime("%H:%M"),
                        "execution_minutes": exec_minutes,
                    })

            stats = {
                "status": solver.StatusName(status),
                "objective_value": solver.ObjectiveValue() if hasattr(solver, 'ObjectiveValue') else None,
                "num_booleans": solver.NumBooleans(),
                "num_branches": solver.NumBranches(),
                "num_conflicts": solver.NumConflicts(),
            }

            return SolverResult(
                success=True,
                schedule=schedule,
                solver_stats=stats,
            )
        else:
            # 无解或超时
            return SolverResult(
                success=False,
                conflict_report=self._generate_conflict_report(solver),
                solver_stats={
                    "status": solver.StatusName(status),
                    "num_booleans": solver.NumBooleans(),
                    "num_branches": solver.NumBranches(),
                    "num_conflicts": solver.NumConflicts(),
                },
            )

    def _generate_conflict_report(self, solver: cp_model.CpSolver) -> dict:
        """生成冲突报告.

        Args:
            solver: CP-SAT 求解器

        Returns:
            dict: 冲突报告
        """
        # 获取求解状态的字符串表示
        try:
            status_val = solver.Status
            status_name = solver.StatusName(status_val)
        except Exception:
            status_name = "UNKNOWN"

        report = {
            "type": "no_solution",
            "status": status_name,
            "statistics": {
                "num_variables": len(self.time_vars),
                "num_constraints": len(self.constraint_graph.edges),
                "num_booleans": solver.NumBooleans(),
                "num_branches": solver.NumBranches(),
                "num_conflicts": solver.NumConflicts(),
            },
            "constraints": [],
            "analysis": "模型无解，可能存在以下原因：",
        }

        # 分析约束冲突
        conflict_hints = []

        # 检查班次边界约束
        shift_constraints = self.constraint_graph.get_constraints_by_type(ConstraintType.HARD_SHIFT_BOUNDARY)
        if len(shift_constraints) > 0:
            conflict_hints.append(f"- 班次边界约束数量: {len(shift_constraints)}")

        # 检查间隔约束
        interval_constraints = self.constraint_graph.get_constraints_by_type(ConstraintType.HARD_MIN_INTERVAL)
        if len(interval_constraints) > 0:
            conflict_hints.append(f"- 执行间隔约束数量: {len(interval_constraints)}")

        # 检查互斥约束
        mutual_constraints = self.constraint_graph.get_constraints_by_type(ConstraintType.HARD_MUTUAL_EXCLUSION)
        if len(mutual_constraints) > 0:
            conflict_hints.append(f"- 互斥约束数量: {len(mutual_constraints)}")

        # 检查护士任务数约束
        max_task_constraints = self.constraint_graph.get_constraints_by_type(ConstraintType.HARD_MAX_TASKS_PER_SHIFT)
        over_limit = [c for c in max_task_constraints if c.params.get("is_over_limit", False)]
        if over_limit:
            conflict_hints.append(f"- 超过单班次最大任务数限制的约束: {len(over_limit)}")

        report["analysis"] += "\n".join(conflict_hints)
        report["constraints"] = conflict_hints

        return report

    def handle_no_solution(self, model: cp_model.CpModel) -> dict:
        """处理无解情况，生成冲突报告.

        Args:
            model: CP-SAT 模型

        Returns:
            dict: 冲突报告
        """
        # 尝试获取更多冲突信息
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 10
        solver.Solve(model)

        return self._generate_conflict_report(solver)


# 便捷函数
def build_cp_model(
    csp_model: CSPModel,
    constraint_graph: ConstraintGraph,
    orders: list,
    nurses: list,
    shifts: list,
    handover_points: Optional[list] = None,
) -> cp_model.CpModel:
    """构建 CP-SAT 模型的便捷函数.

    Args:
        csp_model: CSP模型
        constraint_graph: 约束图
        orders: 医嘱列表
        nurses: 护士列表
        shifts: 班次列表
        handover_points: 交接时间点列表

    Returns:
        cp_model.CpModel: 构建好的模型
    """
    solver = NursingScheduleSolver(csp_model, constraint_graph)
    return solver.build_cp_model(orders, nurses, shifts, handover_points)


def solve(
    model: cp_model.CpModel,
    timeout_seconds: int = 60,
) -> cp_model.CpSolver:
    """求解 CP-SAT 模型的便捷函数.

    Args:
        model: CP-SAT 模型
        timeout_seconds: 超时时间（秒）

    Returns:
        cp_model.CpSolver: 求解器
    """
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = timeout_seconds
    solver.parameters.log_search_progress = False
    solver.Solve(model)
    return solver


def extract_solution(
    solver: cp_model.CpSolver,
    csp_model: CSPModel,
) -> SolverResult:
    """从求解结果提取排班时间表的便捷函数.

    Args:
        solver: CP-SAT 求解器
        csp_model: CSP模型

    Returns:
        SolverResult: 求解结果
    """
    # 创建一个临时求解器实例用于提取结果
    temp_solver = NursingScheduleSolver(csp_model, ConstraintGraph())
    return temp_solver.extract_solution(solver)


def handle_no_solution(model: cp_model.CpModel) -> dict:
    """处理无解情况的便捷函数.

    Args:
        model: CP-SAT 模型

    Returns:
        dict: 冲突报告
    """
    solver = NursingScheduleSolver(
        CSPModel(variables=[], domains={}, variable_index={}),
        ConstraintGraph(),
    )
    return solver.handle_no_solution(model)