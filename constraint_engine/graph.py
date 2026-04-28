"""约束图结构 - 表示变量之间的约束关系."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from .variables import ExecutionVariable


class ConstraintType(Enum):
    """约束类型枚举."""

    # 硬约束（必须满足）
    HARD_SAME_NURSE_CONCURRENT = "same_nurse_concurrent"  # 同一护士不能同时执行两个任务
    HARD_MIN_INTERVAL = "min_interval"  # 同一医嘱执行间隔约束
    HARD_SHIFT_BOUNDARY = "shift_boundary"  # 执行时间必须在班次范围内
    HARD_CROSS_HANDOVER = "cross_handover"  # 执行时间不能跨越交接点
    HARD_MUTUAL_EXCLUSION = "mutual_exclusion"  # 互斥医嘱不能同时执行
    HARD_MAX_TASKS_PER_SHIFT = "max_tasks_per_shift"  # 单班次最大任务数

    # 软约束（优化目标）
    SOFT_WORKLOAD_BALANCE = "workload_balance"  # 工作量均衡
    SOFT_PREFERRED_TIME = "preferred_time"  # 偏好时间

    # 元约束（约束之间的约束）
    META_CONFLICT = "conflict"  # 约束冲突


@dataclass
class ConstraintEdge:
    """约束边，连接两个或多个变量."""

    variables: tuple[ExecutionVariable, ...]  # 参与约束的变量
    constraint_type: ConstraintType
    weight: float = 1.0  # 约束权重（软约束用）
    params: dict = field(default_factory=dict)  # 约束参数

    def __hash__(self):
        # 边的hash基于变量组合和约束类型
        var_hashes = tuple(hash(v) for v in self.variables)
        return hash((var_hashes, self.constraint_type))

    def __repr__(self):
        var_ids = [v.variable_id() for v in self.variables]
        return f"ConstraintEdge({self.constraint_type.value}, vars={var_ids}, weight={self.weight})"

    def involves_variable(self, var: ExecutionVariable) -> bool:
        """检查边是否涉及指定变量"""
        return var in self.variables

    def get_other_variables(self, var: ExecutionVariable) -> list[ExecutionVariable]:
        """获取边的其他变量（排除指定变量）"""
        return [v for v in self.variables if v != var]


@dataclass
class ConstraintGraph:
    """约束图，表示所有变量之间的约束关系.

    使用邻接表实现，支持快速查询某个变量的所有约束关系。
    """

    edges: list[ConstraintEdge] = field(default_factory=list)
    _adjacency: dict[str, list[ConstraintEdge]] = field(default_factory=dict)  # var_id -> edges

    def add_edge(self, edge: ConstraintEdge):
        """添加约束边"""
        self.edges.append(edge)
        # 更新邻接表
        for var in edge.variables:
            var_id = var.variable_id()
            if var_id not in self._adjacency:
                self._adjacency[var_id] = []
            self._adjacency[var_id].append(edge)

    def add_binary_constraint(
        self,
        var1: ExecutionVariable,
        var2: ExecutionVariable,
        constraint_type: ConstraintType,
        weight: float = 1.0,
        **params,
    ):
        """添加二元约束（两个变量之间）"""
        edge = ConstraintEdge(
            variables=(var1, var2),
            constraint_type=constraint_type,
            weight=weight,
            params=params,
        )
        self.add_edge(edge)

    def add_unary_constraint(
        self,
        var: ExecutionVariable,
        constraint_type: ConstraintType,
        weight: float = 1.0,
        **params,
    ):
        """添加一元约束（单个变量）"""
        edge = ConstraintEdge(
            variables=(var,),
            constraint_type=constraint_type,
            weight=weight,
            params=params,
        )
        self.add_edge(edge)

    def get_constraints_for_variable(self, var: ExecutionVariable) -> list[ConstraintEdge]:
        """获取涉及指定变量的所有约束边"""
        return self._adjacency.get(var.variable_id(), [])

    def get_constraint_count(self) -> int:
        """获取约束边总数"""
        return len(self.edges)

    def get_constraints_by_type(self, constraint_type: ConstraintType) -> list[ConstraintEdge]:
        """获取指定类型的所有约束边"""
        return [e for e in self.edges if e.constraint_type == constraint_type]

    def get_hard_constraints(self) -> list[ConstraintEdge]:
        """获取所有硬约束"""
        hard_types = {
            ConstraintType.HARD_SAME_NURSE_CONCURRENT,
            ConstraintType.HARD_MIN_INTERVAL,
            ConstraintType.HARD_SHIFT_BOUNDARY,
            ConstraintType.HARD_CROSS_HANDOVER,
            ConstraintType.HARD_MUTUAL_EXCLUSION,
            ConstraintType.HARD_MAX_TASKS_PER_SHIFT,
        }
        return [e for e in self.edges if e.constraint_type in hard_types]

    def get_soft_constraints(self) -> list[ConstraintEdge]:
        """获取所有软约束"""
        soft_types = {ConstraintType.SOFT_WORKLOAD_BALANCE, ConstraintType.SOFT_PREFERRED_TIME}
        return [e for e in self.edges if e.constraint_type in soft_types]

    def find_conflicts_between_variables(self, var1: ExecutionVariable, var2: ExecutionVariable) -> list[ConstraintEdge]:
        """查找两个变量之间的所有约束"""
        return [e for e in self.edges if var1 in e.variables and var2 in e.variables]

    def remove_edge(self, edge: ConstraintEdge):
        """移除约束边"""
        self.edges.remove(edge)
        # 更新邻接表
        for var in edge.variables:
            var_id = var.variable_id()
            if var_id in self._adjacency:
                self._adjacency[var_id] = [e for e in self._adjacency[var_id] if e != edge]

    def get_variable_count(self) -> int:
        """获取图中涉及的唯一变量数"""
        all_vars = set()
        for edge in self.edges:
            all_vars.update(edge.variables)
        return len(all_vars)

    def summary(self) -> dict:
        """获取图的摘要信息"""
        hard_count = len(self.get_hard_constraints())
        soft_count = len(self.get_soft_constraints())
        return {
            "total_edges": len(self.edges),
            "hard_constraints": hard_count,
            "soft_constraints": soft_count,
            "unique_variables": self.get_variable_count(),
        }

    def __repr__(self):
        return f"ConstraintGraph(edges={len(self.edges)}, variables={self.get_variable_count()})"
