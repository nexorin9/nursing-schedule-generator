"""CSP变量定义 - 每个医嘱的执行时间点作为决策变量."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import time
from typing import Optional, Dict, List


@dataclass
class ExecutionVariable:
    """执行时间决策变量.

    代表某个医嘱在某天某班次内的执行时间点。
    这是约束求解器中的核心决策变量。
    """

    order_id: str
    patient_id: str
    nurse_id: Optional[str]
    day_index: int  # 第几天（0起点）
    shift_type: str  # 班次类型：day/evening/night
    execution_index: int  # 当天第几次执行（如 Q8H 每天3次，则 index=0,1,2）

    def __hash__(self):
        return hash((self.order_id, self.day_index, self.shift_type, self.execution_index))

    def __eq__(self, other):
        if not isinstance(other, ExecutionVariable):
            return False
        return (
            self.order_id == other.order_id
            and self.day_index == other.day_index
            and self.shift_type == other.shift_type
            and self.execution_index == other.execution_index
        )

    def __repr__(self):
        return (
            f"ExecutionVariable(order={self.order_id}, day={self.day_index}, "
            f"shift={self.shift_type}, idx={self.execution_index})"
        )

    def variable_id(self) -> str:
        """生成唯一变量标识符（用于OR-Tools）"""
        return f"{self.order_id}_d{self.day_index}_{self.shift_type}_{self.execution_index}"

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "patient_id": self.patient_id,
            "nurse_id": self.nurse_id,
            "day_index": self.day_index,
            "shift_type": self.shift_type,
            "execution_index": self.execution_index,
        }


@dataclass
class VariableSet:
    """变量集合，管理某一天所有班次的所有执行变量."""

    day_index: int
    variables: list[ExecutionVariable] = field(default_factory=list)

    def add_variable(self, var: ExecutionVariable):
        self.variables.append(var)

    def get_variables_by_shift(self, shift_type: str) -> list[ExecutionVariable]:
        return [v for v in self.variables if v.shift_type == shift_type]

    def get_variables_by_nurse(self, nurse_id: str) -> list[ExecutionVariable]:
        return [v for v in self.variables if v.nurse_id == nurse_id]

    def __iter__(self):
        return iter(self.variables)

    def __len__(self):
        return len(self.variables)


@dataclass
class CSPModel:
    """CSP模型容器，持有所有变量和变量域信息."""

    variables: List[ExecutionVariable] = field(default_factory=list)
    domains: Dict[str, List[time]] = field(default_factory=dict)  # variable_id -> list of feasible times
    variable_index: Dict[str, ExecutionVariable] = field(default_factory=dict)  # 快速查找

    def add_variable(self, var: ExecutionVariable):
        """添加变量到模型"""
        self.variables.append(var)
        self.variable_index[var.variable_id()] = var

    def set_domain(self, var: ExecutionVariable, domain: list[time]):
        """设置变量的可行时间域"""
        self.domains[var.variable_id()] = sorted(domain, key=lambda t: t.hour * 60 + t.minute)

    def get_domain(self, var: ExecutionVariable) -> list[time]:
        """获取变量的可行时间域"""
        return self.domains.get(var.variable_id(), [])

    def get_variable(self, var_id: str) -> Optional[ExecutionVariable]:
        """根据ID获取变量"""
        return self.variable_index.get(var_id)

    def __iter__(self):
        return iter(self.variables)

    def __len__(self):
        return len(self.variables)
