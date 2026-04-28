"""测试间隔约束."""

import pytest
from datetime import time

from constraint_engine.variables import ExecutionVariable, CSPModel
from constraint_engine.interval_constraints import (
    enforce_min_interval,
    enforce_mutual_exclusion,
    validate_min_interval,
    get_interval_violations,
    get_mutual_exclusion_violations,
    time_to_minutes,
    minutes_to_time,
)
from constraint_engine.graph import ConstraintType


class TestMinInterval:
    """测试最小间隔约束."""

    def test_enforce_min_interval_basic(self):
        """测试基本的间隔约束生成."""
        csp = CSPModel()

        # 创建一个Q8H医嘱（每天3次执行）
        order_id = "order1"
        for i in range(3):
            var = ExecutionVariable(
                order_id=order_id,
                patient_id="patient1",
                nurse_id="nurse1",
                day_index=0,
                shift_type="day",
                execution_index=i,
            )
            csp.add_variable(var)

        order_intervals = {order_id: 8.0}  # 8小时间隔

        graph = enforce_min_interval(csp, order_intervals)

        # 3个变量应该有2个间隔约束（相邻对）
        min_interval_constraints = graph.get_constraints_by_type(ConstraintType.HARD_MIN_INTERVAL)
        assert len(min_interval_constraints) == 2

    def test_enforce_min_interval_multi_day(self):
        """测试跨天医嘱的间隔约束."""
        csp = CSPModel()

        order_id = "order1"
        # 模拟2天，每天2次执行
        for day in range(2):
            for exec_idx in range(2):
                var = ExecutionVariable(
                    order_id=order_id,
                    patient_id="patient1",
                    nurse_id="nurse1",
                    day_index=day,
                    shift_type="day",
                    execution_index=exec_idx,
                )
                csp.add_variable(var)

        order_intervals = {order_id: 6.0}  # Q6H

        graph = enforce_min_interval(csp, order_intervals)

        # 4个变量应该有3个间隔约束
        min_interval_constraints = graph.get_constraints_by_type(ConstraintType.HARD_MIN_INTERVAL)
        assert len(min_interval_constraints) == 3

    def test_enforce_min_interval_different_orders(self):
        """测试多个不同医嘱的间隔约束."""
        csp = CSPModel()

        # 添加两个不同间隔的医嘱
        for order_id, interval_hours in [("order1", 4.0), ("order2", 12.0)]:
            for i in range(2):
                var = ExecutionVariable(
                    order_id=order_id,
                    patient_id="patient1",
                    nurse_id="nurse1",
                    day_index=0,
                    shift_type="day",
                    execution_index=i,
                )
                csp.add_variable(var)

        order_intervals = {"order1": 4.0, "order2": 12.0}

        graph = enforce_min_interval(csp, order_intervals)

        # 每个医嘱2个变量 = 1个约束，共2个医嘱 = 2个约束
        min_interval_constraints = graph.get_constraints_by_type(ConstraintType.HARD_MIN_INTERVAL)
        assert len(min_interval_constraints) == 2

    def test_enforce_min_interval_default_interval(self):
        """测试默认间隔（医嘱不在order_intervals中）."""
        csp = CSPModel()

        var1 = ExecutionVariable(
            order_id="unknown_order",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="day",
            execution_index=0,
        )
        var2 = ExecutionVariable(
            order_id="unknown_order",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="day",
            execution_index=1,
        )
        csp.add_variable(var1)
        csp.add_variable(var2)

        # 不提供该医嘱的间隔，应该使用默认值8.0
        order_intervals = {}  # 空字典

        graph = enforce_min_interval(csp, order_intervals)

        min_interval_constraints = graph.get_constraints_by_type(ConstraintType.HARD_MIN_INTERVAL)
        assert len(min_interval_constraints) == 1
        # 验证默认间隔
        constraint = min_interval_constraints[0]
        assert constraint.params["min_interval_minutes"] == 8.0 * 60 - 15

    def test_enforce_min_interval_empty_model(self):
        """测试空CSP模型的间隔约束."""
        csp = CSPModel()
        graph = enforce_min_interval(csp, {"order1": 8.0})

        assert graph.get_constraint_count() == 0


class TestMutualExclusion:
    """测试互斥约束."""

    def test_enforce_mutual_exclusion_basic(self):
        """测试基本的互斥约束生成."""
        csp = CSPModel()

        # 创建两个医嘱的变量
        for order_id in ["order1", "order2"]:
            var = ExecutionVariable(
                order_id=order_id,
                patient_id="patient1",
                nurse_id="nurse1",
                day_index=0,
                shift_type="day",
                execution_index=0,
            )
            csp.add_variable(var)

        exclusive_pairs = [("order1", "order2")]

        graph = enforce_mutual_exclusion(csp, exclusive_pairs)

        # 应该有一个互斥约束
        mutual_constraints = graph.get_constraints_by_type(ConstraintType.HARD_MUTUAL_EXCLUSION)
        assert len(mutual_constraints) == 1

    def test_enforce_mutual_exclusion_multi_day(self):
        """测试跨天医嘱的互斥约束（只约束同一天同时段）."""
        csp = CSPModel()

        # order1 在 day0
        var1_day0 = ExecutionVariable(
            order_id="order1",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="day",
            execution_index=0,
        )
        # order2 在 day0
        var2_day0 = ExecutionVariable(
            order_id="order2",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="day",
            execution_index=0,
        )
        # order1 在 day1
        var1_day1 = ExecutionVariable(
            order_id="order1",
            patient_id="patient1",
            nurse_id="nurse1",
            day_index=1,
            shift_type="day",
            execution_index=0,
        )

        csp.add_variable(var1_day0)
        csp.add_variable(var2_day0)
        csp.add_variable(var1_day1)

        exclusive_pairs = [("order1", "order2")]

        graph = enforce_mutual_exclusion(csp, exclusive_pairs)

        # 只有同一天同时段的才会添加约束
        # day0的order1和order2应该约束，day1的order1不应该约束
        mutual_constraints = graph.get_constraints_by_type(ConstraintType.HARD_MUTUAL_EXCLUSION)
        assert len(mutual_constraints) == 1

    def test_enforce_mutual_exclusion_no_pairs(self):
        """测试没有指定互斥对的情况."""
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

        graph = enforce_mutual_exclusion(csp, exclusive_pairs=None)

        assert graph.get_constraint_count() == 0

    def test_enforce_mutual_exclusion_empty_pairs(self):
        """测试空互斥对列表."""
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

        graph = enforce_mutual_exclusion(csp, exclusive_pairs=[])

        assert graph.get_constraint_count() == 0


class TestValidation:
    """测试约束验证功能."""

    def test_validate_min_interval_empty(self):
        """测试空变量列表的验证."""
        variables = []
        order_intervals = {"order1": 8.0}

        is_valid, violations = validate_min_interval(variables, order_intervals)

        assert is_valid is True
        assert len(violations) == 0


class TestIntervalViolations:
    """测试间隔违反检测."""

    def test_get_interval_violations_none(self):
        """测试无违规情况."""
        schedule = [
            {
                "order_id": "order1",
                "day_index": 0,
                "execution_index": 0,
                "execution_time": "08:00",
                "shift_type": "day",
            },
            {
                "order_id": "order1",
                "day_index": 0,
                "execution_index": 1,
                "execution_time": "16:00",
                "shift_type": "day",
            },
        ]
        order_intervals = {"order1": 8.0}

        violations = get_interval_violations(schedule, order_intervals)

        assert len(violations) == 0

    def test_get_interval_violations_small_interval(self):
        """测试间隔太小的情况."""
        schedule = [
            {
                "order_id": "order1",
                "day_index": 0,
                "execution_index": 0,
                "execution_time": "08:00",
                "shift_type": "day",
            },
            {
                "order_id": "order1",
                "day_index": 0,
                "execution_index": 1,
                "execution_time": "09:00",  # 只隔1小时，小于Q8H
                "shift_type": "day",
            },
        ]
        order_intervals = {"order1": 8.0}  # 允许-15分钟偏差 = 465分钟

        violations = get_interval_violations(schedule, order_intervals)

        assert len(violations) == 1
        assert "order1" in violations[0]

    def test_get_interval_violations_cross_day(self):
        """测试跨天情况（不检查跨天间隔）."""
        schedule = [
            {
                "order_id": "order1",
                "day_index": 0,
                "execution_index": 0,
                "execution_time": "23:00",
                "shift_type": "day",
            },
            {
                "order_id": "order1",
                "day_index": 1,
                "execution_index": 0,
                "execution_time": "07:00",  # 跨天，不检查
                "shift_type": "day",
            },
        ]
        order_intervals = {"order1": 8.0}

        violations = get_interval_violations(schedule, order_intervals)

        # 跨天不检查，所以应该没有违规
        assert len(violations) == 0


class TestMutualExclusionViolations:
    """测试互斥约束违反检测."""

    def test_get_mutual_exclusion_violations_none(self):
        """测试无违规情况."""
        schedule = [
            {
                "order_id": "order1",
                "day_index": 0,
                "execution_time": "08:00",
                "shift_type": "day",
            },
            {
                "order_id": "order2",
                "day_index": 0,
                "execution_time": "10:00",  # 不同时间
                "shift_type": "day",
            },
        ]
        exclusive_pairs = [("order1", "order2")]

        violations = get_mutual_exclusion_violations(schedule, exclusive_pairs)

        assert len(violations) == 0

    def test_get_mutual_exclusion_violations_conflict(self):
        """测试同时执行违规情况."""
        schedule = [
            {
                "order_id": "order1",
                "day_index": 0,
                "execution_time": "08:00",
                "shift_type": "day",
            },
            {
                "order_id": "order2",
                "day_index": 0,
                "execution_time": "08:00",  # 同时执行
                "shift_type": "day",
            },
        ]
        exclusive_pairs = [("order1", "order2")]

        violations = get_mutual_exclusion_violations(schedule, exclusive_pairs)

        assert len(violations) == 1
        assert "order1" in violations[0] and "order2" in violations[0]

    def test_get_mutual_exclusion_violations_different_days(self):
        """测试不同天的同时执行不算违规."""
        schedule = [
            {
                "order_id": "order1",
                "day_index": 0,
                "execution_time": "08:00",
                "shift_type": "day",
            },
            {
                "order_id": "order2",
                "day_index": 1,  # 不同天
                "execution_time": "08:00",
                "shift_type": "day",
            },
        ]
        exclusive_pairs = [("order1", "order2")]

        violations = get_mutual_exclusion_violations(schedule, exclusive_pairs)

        assert len(violations) == 0


class TestHelperFunctions:
    """测试辅助函数."""

    def test_time_to_minutes_basic(self):
        """测试基本的时间转分钟."""
        assert time_to_minutes(time(8, 0)) == 8 * 60
        assert time_to_minutes(time(12, 30)) == 12 * 60 + 30
        assert time_to_minutes(time(0, 0)) == 0

    def test_minutes_to_time_basic(self):
        """测试基本的分钟转时间."""
        assert minutes_to_time(0) == time(0, 0)
        assert minutes_to_time(8 * 60) == time(8, 0)
        assert minutes_to_time(12 * 60 + 30) == time(12, 30)

    def test_minutes_to_time_wraps(self):
        """测试分钟转换的跨午夜处理."""
        assert minutes_to_time(24 * 60) == time(0, 0)
        assert minutes_to_time(25 * 60) == time(1, 0)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])