"""单元测试 - CSP变量定义."""

import pytest
from datetime import time

from constraint_engine.variables import ExecutionVariable, VariableSet, CSPModel
from constraint_engine.domain import TimeWindowDomain, DomainFactory, TimeWindow
from constraint_engine.graph import ConstraintGraph, ConstraintEdge, ConstraintType


class TestExecutionVariable:
    """测试ExecutionVariable类"""

    def test_variable_creation(self):
        var = ExecutionVariable(
            order_id="ORDER_001",
            patient_id="P001",
            nurse_id="N001",
            day_index=0,
            shift_type="day",
            execution_index=0,
        )
        assert var.order_id == "ORDER_001"
        assert var.day_index == 0
        assert var.shift_type == "day"
        assert var.execution_index == 0

    def test_variable_id(self):
        var = ExecutionVariable(
            order_id="ORDER_001",
            patient_id="P001",
            nurse_id=None,
            day_index=0,
            shift_type="day",
            execution_index=0,
        )
        assert var.variable_id() == "ORDER_001_d0_day_0"

    def test_variable_hash(self):
        var1 = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        var2 = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        var3 = ExecutionVariable("O2", "P1", None, 0, "day", 0)
        assert hash(var1) == hash(var2)
        assert hash(var1) != hash(var3)

    def test_variable_equality(self):
        var1 = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        var2 = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        var3 = ExecutionVariable("O2", "P1", None, 0, "day", 0)
        assert var1 == var2
        assert var1 != var3

    def test_to_dict(self):
        var = ExecutionVariable("O1", "P1", "N1", 0, "day", 0)
        d = var.to_dict()
        assert d["order_id"] == "O1"
        assert d["patient_id"] == "P1"
        assert d["nurse_id"] == "N1"
        assert d["day_index"] == 0
        assert d["shift_type"] == "day"
        assert d["execution_index"] == 0


class TestVariableSet:
    """测试VariableSet类"""

    def test_add_and_iterate(self):
        vs = VariableSet(day_index=0)
        var1 = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        var2 = ExecutionVariable("O2", "P1", None, 0, "day", 0)
        vs.add_variable(var1)
        vs.add_variable(var2)
        assert len(vs) == 2
        assert list(vs) == [var1, var2]

    def test_filter_by_shift(self):
        vs = VariableSet(day_index=0)
        var1 = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        var2 = ExecutionVariable("O2", "P1", None, 0, "evening", 0)
        var3 = ExecutionVariable("O3", "P1", None, 0, "day", 1)
        vs.add_variable(var1)
        vs.add_variable(var2)
        vs.add_variable(var3)
        day_vars = vs.get_variables_by_shift("day")
        assert len(day_vars) == 2
        assert var1 in day_vars
        assert var3 in day_vars
        assert var2 not in day_vars

    def test_filter_by_nurse(self):
        vs = VariableSet(day_index=0)
        var1 = ExecutionVariable("O1", "P1", "N1", 0, "day", 0)
        var2 = ExecutionVariable("O2", "P1", "N2", 0, "day", 0)
        vs.add_variable(var1)
        vs.add_variable(var2)
        n1_vars = vs.get_variables_by_nurse("N1")
        assert len(n1_vars) == 1
        assert var1 in n1_vars


class TestCSPModel:
    """测试CSPModel类"""

    def test_add_variable(self):
        model = CSPModel()
        var = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        model.add_variable(var)
        assert len(model) == 1
        assert model.get_variable(var.variable_id()) == var

    def test_set_and_get_domain(self):
        model = CSPModel()
        var = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        model.add_variable(var)
        domain_times = [time(8, 0), time(8, 5), time(8, 10)]
        model.set_domain(var, domain_times)
        retrieved = model.get_domain(var)
        assert len(retrieved) == 3
        assert time(8, 0) in retrieved

    def test_domain_defaults_to_empty(self):
        model = CSPModel()
        var = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        model.add_variable(var)
        assert model.get_domain(var) == []


class TestTimeWindow:
    """测试TimeWindow类"""

    def test_contains_normal(self):
        tw = TimeWindow(start=time(8, 0), end=time(16, 0))
        assert tw.contains(time(8, 0)) is True
        assert tw.contains(time(12, 0)) is True
        assert tw.contains(time(15, 59)) is True
        assert tw.contains(time(16, 0)) is False
        assert tw.contains(time(7, 59)) is False

    def test_contains_overnight(self):
        tw = TimeWindow(start=time(22, 0), end=time(6, 0))
        assert tw.contains(time(23, 0)) is True
        assert tw.contains(time(0, 0)) is True
        assert tw.contains(time(5, 59)) is True
        assert tw.contains(time(6, 0)) is False
        assert tw.contains(time(21, 59)) is False

    def test_duration_minutes(self):
        tw = TimeWindow(start=time(8, 0), end=time(16, 0))
        assert tw.duration_minutes() == 480  # 8 hours

    def test_duration_minutes_overnight(self):
        tw = TimeWindow(start=time(22, 0), end=time(6, 0))
        assert tw.duration_minutes() == 480  # 8 hours

    def test_overlaps(self):
        tw1 = TimeWindow(start=time(8, 0), end=time(12, 0))
        tw2 = TimeWindow(start=time(11, 0), end=time(15, 0))
        tw3 = TimeWindow(start=time(12, 0), end=time(16, 0))
        tw4 = TimeWindow(start=time(16, 0), end=time(20, 0))
        assert tw1.overlaps(tw2) is True
        assert tw1.overlaps(tw3) is False  # 12:00 is end of tw1, start of tw3 (exclusive)
        assert tw1.overlaps(tw4) is False


class TestTimeWindowDomain:
    """测试TimeWindowDomain类"""

    def test_empty_domain(self):
        domain = TimeWindowDomain()
        assert domain.is_empty() is True
        assert len(domain) == 0

    def test_get_all_times(self):
        tw = TimeWindow(start=time(8, 0), end=time(8, 30))
        domain = TimeWindowDomain([tw])
        times = domain.get_all_times(step_minutes=5)
        assert len(times) == 6  # 8:00, 8:05, 8:10, 8:15, 8:20, 8:25
        assert time(8, 0) in times
        assert time(8, 25) in times
        assert time(8, 30) not in times

    def test_multiple_windows(self):
        tw1 = TimeWindow(start=time(8, 0), end=time(10, 0))
        tw2 = TimeWindow(start=time(14, 0), end=time(16, 0))
        domain = TimeWindowDomain([tw1, tw2])
        times = domain.get_all_times(step_minutes=60)
        assert time(8, 0) in times
        assert time(9, 0) in times
        assert time(14, 0) in times
        assert time(15, 0) in times
        assert time(10, 0) not in times


class TestDomainFactory:
    """测试DomainFactory类"""

    def test_intersect_windows(self):
        # 窗口1: 08:00-16:00, 窗口2: 10:00-18:00 => 交集: 10:00-16:00
        w1 = TimeWindow(start=time(8, 0), end=time(16, 0))
        w2 = TimeWindow(start=time(10, 0), end=time(18, 0))
        domain = DomainFactory._intersect_windows(w1, w2)
        times = domain.get_all_times(step_minutes=60)
        assert time(8, 0) not in times
        assert time(10, 0) in times
        assert time(15, 0) in times
        assert time(16, 0) not in times

    def test_intersect_windows_no_overlap(self):
        w1 = TimeWindow(start=time(8, 0), end=time(10, 0))
        w2 = TimeWindow(start=time(12, 0), end=time(14, 0))
        domain = DomainFactory._intersect_windows(w1, w2)
        assert domain.is_empty() is True

    def test_create_domain_for_order(self):
        # 医嘱首选时间 08:00-10:00, 班次 08:00-16:00
        domain = DomainFactory.create_domain_for_order(
            order_preferred_start=time(8, 0),
            order_preferred_end=time(10, 0),
            shift_start=time(8, 0),
            shift_end=time(16, 0),
            shift_handover=time(16, 0),
        )
        times = domain.get_all_times(step_minutes=30)
        assert time(8, 0) in times
        assert time(9, 30) in times
        assert time(9, 0) in times
        assert time(10, 0) not in times  # exclusive end of preferred window:00 is end of preferred window
        assert time(10, 30) not in times


class TestConstraintGraph:
    """测试ConstraintGraph类"""

    def test_add_binary_constraint(self):
        graph = ConstraintGraph()
        var1 = ExecutionVariable("O1", "P1", "N1", 0, "day", 0)
        var2 = ExecutionVariable("O2", "P1", "N1", 0, "day", 0)
        graph.add_binary_constraint(var1, var2, ConstraintType.HARD_SAME_NURSE_CONCURRENT)
        assert graph.get_constraint_count() == 1

    def test_add_unary_constraint(self):
        graph = ConstraintGraph()
        var = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        graph.add_unary_constraint(var, ConstraintType.HARD_SHIFT_BOUNDARY)
        assert graph.get_constraint_count() == 1

    def test_get_constraints_for_variable(self):
        graph = ConstraintGraph()
        var1 = ExecutionVariable("O1", "P1", "N1", 0, "day", 0)
        var2 = ExecutionVariable("O2", "P1", "N1", 0, "day", 0)
        var3 = ExecutionVariable("O3", "P1", "N1", 0, "day", 0)
        graph.add_binary_constraint(var1, var2, ConstraintType.HARD_SAME_NURSE_CONCURRENT)
        graph.add_binary_constraint(var2, var3, ConstraintType.HARD_SAME_NURSE_CONCURRENT)
        constraints = graph.get_constraints_for_variable(var2)
        assert len(constraints) == 2

    def test_hard_vs_soft_constraints(self):
        graph = ConstraintGraph()
        var1 = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        var2 = ExecutionVariable("O2", "P1", None, 0, "day", 0)
        graph.add_unary_constraint(var1, ConstraintType.HARD_SHIFT_BOUNDARY)
        graph.add_binary_constraint(var1, var2, ConstraintType.SOFT_WORKLOAD_BALANCE)
        assert len(graph.get_hard_constraints()) == 1
        assert len(graph.get_soft_constraints()) == 1

    def test_get_constraints_by_type(self):
        graph = ConstraintGraph()
        var1 = ExecutionVariable("O1", "P1", "N1", 0, "day", 0)
        var2 = ExecutionVariable("O2", "P1", "N1", 0, "day", 0)
        graph.add_binary_constraint(var1, var2, ConstraintType.HARD_SAME_NURSE_CONCURRENT)
        graph.add_binary_constraint(var1, var2, ConstraintType.HARD_MIN_INTERVAL)
        constraints = graph.get_constraints_by_type(ConstraintType.HARD_SAME_NURSE_CONCURRENT)
        assert len(constraints) == 1

    def test_find_conflicts_between_variables(self):
        graph = ConstraintGraph()
        var1 = ExecutionVariable("O1", "P1", "N1", 0, "day", 0)
        var2 = ExecutionVariable("O2", "P1", "N1", 0, "day", 0)
        graph.add_binary_constraint(var1, var2, ConstraintType.HARD_SAME_NURSE_CONCURRENT)
        graph.add_binary_constraint(var1, var2, ConstraintType.HARD_MIN_INTERVAL)
        conflicts = graph.find_conflicts_between_variables(var1, var2)
        assert len(conflicts) == 2

    def test_summary(self):
        graph = ConstraintGraph()
        var1 = ExecutionVariable("O1", "P1", None, 0, "day", 0)
        var2 = ExecutionVariable("O2", "P1", None, 0, "day", 0)
        graph.add_unary_constraint(var1, ConstraintType.HARD_SHIFT_BOUNDARY)
        graph.add_binary_constraint(var1, var2, ConstraintType.SOFT_WORKLOAD_BALANCE)
        summary = graph.summary()
        assert summary["total_edges"] == 2
        assert summary["hard_constraints"] == 1
        assert summary["soft_constraints"] == 1
        assert summary["unique_variables"] == 2
