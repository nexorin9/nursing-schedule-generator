"""测试班次边界约束."""

import pytest
from datetime import time

from constraint_engine.variables import ExecutionVariable, CSPModel
from constraint_engine.shift_constraints import (
    enforce_shift_boundary,
    enforce_no_cross_handover,
    enforce_max_tasks_per_nurse_per_shift,
    validate_shift_boundary_enforcement,
    get_shift_handover_conflicts,
    calculate_shift_coverage,
)
from constraint_engine.graph import ConstraintType
from data.models import Shift
from data.shift_schedule import HandoverPoint


class TestShiftBoundary:
    """测试班次边界约束."""

    def test_enforce_shift_boundary_basic(self):
        """测试基本的班次边界约束生成."""
        # 创建CSP模型
        csp = CSPModel()

        # 创建测试变量
        var1 = ExecutionVariable(
            order_id="order1",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="day",
            execution_index=0,
        )
        var2 = ExecutionVariable(
            order_id="order1",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="evening",
            execution_index=0,
        )

        csp.add_variable(var1)
        csp.add_variable(var2)

        # 创建班次配置
        shifts = [
            Shift(type="day", start_time=time(8, 0), end_time=time(16, 0), handover_time=time(16, 0)),
            Shift(type="evening", start_time=time(16, 0), end_time=time(0, 0), handover_time=time(0, 0)),
            Shift(type="night", start_time=time(0, 0), end_time=time(8, 0), handover_time=time(8, 0)),
        ]

        # 执行约束
        graph = enforce_shift_boundary(csp, shifts)

        # 验证约束图
        assert graph.get_constraint_count() == 2
        hard_constraints = graph.get_hard_constraints()
        assert len(hard_constraints) == 2

    def test_enforce_shift_boundary_with_invalid_shift_type(self):
        """测试无效班次类型的变量被忽略."""
        csp = CSPModel()

        var1 = ExecutionVariable(
            order_id="order1",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="invalid_shift",  # 无效的班次类型
            execution_index=0,
        )
        csp.add_variable(var1)

        shifts = [
            Shift(type="day", start_time=time(8, 0), end_time=time(16, 0), handover_time=time(16, 0)),
        ]

        graph = enforce_shift_boundary(csp, shifts)

        # 应该没有约束，因为班次类型不匹配
        assert graph.get_constraint_count() == 0

    def test_enforce_shift_boundary_multiple_vars_same_shift(self):
        """测试同一班次的多个变量."""
        csp = CSPModel()

        for i in range(5):
            var = ExecutionVariable(
                order_id=f"order{i}",
                patient_id="patient1",
                nurse_id="nurse1",
                day_index=0,
                shift_type="day",
                execution_index=i,
            )
            csp.add_variable(var)

        shifts = [
            Shift(type="day", start_time=time(8, 0), end_time=time(16, 0), handover_time=time(16, 0)),
        ]

        graph = enforce_shift_boundary(csp, shifts)

        assert graph.get_constraint_count() == 5


class TestNoCrossHandover:
    """测试不跨越交接时间点约束."""

    def test_enforce_no_cross_handover_basic(self):
        """测试基本的不跨越约束生成."""
        csp = CSPModel()

        var1 = ExecutionVariable(
            order_id="order1",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="day",
            execution_index=0,
        )
        var2 = ExecutionVariable(
            order_id="order1",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="evening",
            execution_index=0,
        )

        csp.add_variable(var1)
        csp.add_variable(var2)

        handover_points = [
            HandoverPoint(time=time(16, 0), from_shift="day", to_shift="evening"),
            HandoverPoint(time=time(0, 0), from_shift="evening", to_shift="night"),
        ]

        # 创建一个简单的order列表
        from data.models import LongTermOrder
        orders = [
            LongTermOrder(
                id="order1",
                patient_id="patient1",
                patient_name="张三",
                drug_name="药物A",
                dosage="10mg",
                unit="mg",
                interval_hours=8,
                preferred_window_start=time(8, 0),
                preferred_window_end=time(20, 0),
            )
        ]

        graph = enforce_no_cross_handover(csp, handover_points, orders)

        # 应该包含一元约束（禁止时间点）和二元约束（相邻执行）
        assert graph.get_constraint_count() > 0

    def test_handover_times_set_creation(self):
        """测试交接时间点集合的创建."""
        csp = CSPModel()

        var = ExecutionVariable(
            order_id="order1",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="day",
            execution_index=0,
        )
        csp.add_variable(var)

        handover_points = [
            HandoverPoint(time=time(16, 0), from_shift="day", to_shift="evening"),
            HandoverPoint(time=time(0, 0), from_shift="evening", to_shift="night"),
        ]

        from data.models import LongTermOrder
        orders = [
            LongTermOrder(
                id="order1",
                patient_id="patient1",
                patient_name="张三",
                drug_name="药物A",
                dosage="10mg",
                unit="mg",
                interval_hours=8,
                preferred_window_start=time(8, 0),
                preferred_window_end=time(20, 0),
            )
        ]

        graph = enforce_no_cross_handover(csp, handover_points, orders)

        # 验证约束存在
        constraints = graph.get_constraints_for_variable(var)
        assert len(constraints) > 0


class TestMaxTasksPerShift:
    """测试单班次最大任务数约束."""

    def test_enforce_max_tasks_basic(self):
        """测试基本的最大任务数约束."""
        csp = CSPModel()

        # 创建10个任务（超过默认上限8个）
        for i in range(10):
            var = ExecutionVariable(
                order_id=f"order{i}",
                patient_id="patient1",
                nurse_id="nurse1",
                day_index=0,
                shift_type="day",
                execution_index=i,
            )
            csp.add_variable(var)

        graph = enforce_max_tasks_per_nurse_per_shift(csp, max_tasks=8)

        # 应该为每个变量添加约束
        assert graph.get_constraint_count() > 0

    def test_enforce_max_tasks_under_limit(self):
        """测试未超过限制的情况."""
        csp = CSPModel()

        # 创建5个任务（低于上限8个）
        for i in range(5):
            var = ExecutionVariable(
                order_id=f"order{i}",
                patient_id="patient1",
                nurse_id="nurse1",
                day_index=0,
                shift_type="day",
                execution_index=i,
            )
            csp.add_variable(var)

        graph = enforce_max_tasks_per_nurse_per_shift(csp, max_tasks=8)

        # 仍然会添加约束（只是标记当前数量）
        assert graph.get_constraint_count() > 0

    def test_enforce_max_tasks_custom_limit(self):
        """测试自定义上限."""
        csp = CSPModel()

        for i in range(15):
            var = ExecutionVariable(
                order_id=f"order{i}",
                patient_id="patient1",
                nurse_id="nurse1",
                day_index=0,
                shift_type="day",
                execution_index=i,
            )
            csp.add_variable(var)

        graph = enforce_max_tasks_per_nurse_per_shift(csp, max_tasks=10)

        # 验证约束数量
        constraints = graph.get_constraints_by_type(ConstraintType.HARD_MAX_TASKS_PER_SHIFT)
        assert len(constraints) == 15


class TestValidation:
    """测试约束验证功能."""

    def test_validate_shift_boundary_empty(self):
        """测试空变量列表的验证."""
        variables = []
        shifts = [
            Shift(type="day", start_time=time(8, 0), end_time=time(16, 0), handover_time=time(16, 0)),
        ]
        handover_points = [
            HandoverPoint(time=time(16, 0), from_shift="day", to_shift="evening"),
        ]

        is_valid, violations = validate_shift_boundary_enforcement(variables, shifts, handover_points)

        assert is_valid is True
        assert len(violations) == 0

    def test_get_shift_handover_conflicts_empty(self):
        """测试空变量列表的冲突检测."""
        variables = []
        handover_points = [
            HandoverPoint(time=time(16, 0), from_shift="day", to_shift="evening"),
        ]

        conflicts = get_shift_handover_conflicts(variables, handover_points)

        assert len(conflicts) == 0


class TestCoverageCalculation:
    """测试班次覆盖率计算."""

    def test_calculate_shift_coverage_basic(self):
        """测试基本的覆盖率计算."""
        variables = []
        for i in range(10):
            var = ExecutionVariable(
                order_id=f"order{i}",
                patient_id="patient1",
                nurse_id="nurse1",
                day_index=0,
                shift_type="day" if i < 6 else "evening",
                execution_index=i,
            )
            variables.append(var)

        shifts = [
            Shift(type="day", start_time=time(8, 0), end_time=time(16, 0), handover_time=time(16, 0)),
            Shift(type="evening", start_time=time(16, 0), end_time=time(0, 0), handover_time=time(0, 0)),
        ]

        coverage = calculate_shift_coverage(variables, shifts)

        assert "day" in coverage
        assert "evening" in coverage
        assert coverage["day"]["total"] == 6
        assert coverage["evening"]["total"] == 4

    def test_calculate_shift_coverage_empty(self):
        """测试空变量列表的覆盖率."""
        variables = []
        shifts = [
            Shift(type="day", start_time=time(8, 0), end_time=time(16, 0), handover_time=time(16, 0)),
        ]

        coverage = calculate_shift_coverage(variables, shifts)

        assert coverage["day"]["total"] == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])