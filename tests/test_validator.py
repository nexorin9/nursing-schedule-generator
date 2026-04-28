"""解决方案验证器测试."""

import pytest
from datetime import time

from constraint_engine.solution_validator import (
    validate_solution,
    generate_validation_report,
    ValidationResult,
    time_to_minutes,
)
from constraint_engine.graph import ConstraintGraph, ConstraintType
from constraint_engine.variables import ExecutionVariable


class TestTimeToMinutes:
    """时间转换工具函数测试."""

    def test_time_string_to_minutes(self):
        """测试时间字符串转分钟数."""
        assert time_to_minutes("08:00") == 480
        assert time_to_minutes("00:00") == 0
        assert time_to_minutes("23:59") == 1439
        assert time_to_minutes("12:30") == 750

    def test_time_object_to_minutes(self):
        """测试 time 对象转分钟数."""
        assert time_to_minutes(time(8, 0)) == 480
        assert time_to_minutes(time(0, 0)) == 0
        assert time_to_minutes(time(23, 59)) == 1439
        assert time_to_minutes(time(12, 30)) == 750


class TestValidationResult:
    """验证结果类测试."""

    def test_validation_result_initial_state(self):
        """测试验证结果初始状态."""
        result = ValidationResult()
        assert result.is_valid is True
        assert len(result.hard_constraint_violations) == 0
        assert len(result.soft_constraint_violations) == 0
        assert len(result.warnings) == 0

    def test_add_hard_violation(self):
        """测试添加硬约束违反."""
        result = ValidationResult()
        result.add_hard_violation("测试硬约束违反")
        assert result.is_valid is False
        assert len(result.hard_constraint_violations) == 1
        assert result.hard_constraint_violations[0] == "测试硬约束违反"

    def test_add_soft_violation(self):
        """测试添加软约束违反."""
        result = ValidationResult()
        result.add_soft_violation("测试软约束违反")
        assert result.is_valid is True  # 软约束违反不影响 is_valid
        assert len(result.soft_constraint_violations) == 1

    def test_add_warning(self):
        """测试添加警告."""
        result = ValidationResult()
        result.add_warning("测试警告")
        assert len(result.warnings) == 1

    def test_summary_valid(self):
        """测试验证通过时的摘要."""
        result = ValidationResult()
        result.is_valid = True
        summary = result.summary()
        assert "✓ 验证通过" in summary

    def test_summary_invalid(self):
        """测试验证失败时的摘要."""
        result = ValidationResult()
        result.add_hard_violation("硬约束违反1")
        result.add_hard_violation("硬约束违反2")
        summary = result.summary()
        assert "✗ 验证失败" in summary
        assert "硬约束违反 (2 项)" in summary


class TestValidateSolution:
    """排班验证测试."""

    def test_empty_schedule(self):
        """测试空排班结果."""
        result = validate_solution([], ConstraintGraph())
        assert result.is_valid is False
        assert any("为空" in v for v in result.hard_constraint_violations)

    def test_valid_single_task(self):
        """测试单任务排班（始终有效）."""
        schedule = [{
            "order_id": "order1",
            "nurse_id": "nurse1",
            "execution_time": "08:00",
            "day_index": 0,
            "shift_type": "day",
        }]
        result = validate_solution(schedule, ConstraintGraph())
        assert result.is_valid is True

    def test_same_nurse_same_time_conflict(self):
        """测试同一护士同一时刻执行多个任务的冲突."""
        schedule = [
            {
                "order_id": "order1",
                "nurse_id": "nurse1",
                "execution_time": "08:00",
                "day_index": 0,
                "shift_type": "day",
            },
            {
                "order_id": "order2",
                "nurse_id": "nurse1",
                "execution_time": "08:15",  # 与上一个任务相隔15分钟（<30分钟窗口）
                "day_index": 0,
                "shift_type": "day",
            },
        ]
        result = validate_solution(schedule, ConstraintGraph())
        assert result.is_valid is False
        assert any("同时执行" in v for v in result.hard_constraint_violations)

    def test_same_nurse_separated_tasks(self):
        """测试同一护士相隔30分钟以上的任务（无冲突）."""
        schedule = [
            {
                "order_id": "order1",
                "nurse_id": "nurse1",
                "execution_time": "08:00",
                "day_index": 0,
                "shift_type": "day",
            },
            {
                "order_id": "order2",
                "nurse_id": "nurse1",
                "execution_time": "08:35",  # 与上一个任务相隔35分钟
                "day_index": 0,
                "shift_type": "day",
            },
        ]
        result = validate_solution(schedule, ConstraintGraph())
        assert result.is_valid is True

    def test_max_tasks_per_shift_violation(self):
        """测试单班次最大任务数约束违反."""
        # 创建9个任务（超过默认的8个上限）
        schedule = [
            {
                "order_id": f"order{i}",
                "nurse_id": "nurse1",
                "execution_time": f"{8 + i * 30 // 60}:{i * 30 % 60}",
                "day_index": 0,
                "shift_type": "day",
            }
            for i in range(9)
        ]
        result = validate_solution(schedule, ConstraintGraph(), max_tasks_per_shift=8)
        assert result.is_valid is False
        assert any("超过上限" in v for v in result.hard_constraint_violations)

    def test_max_tasks_per_shift_ok(self):
        """测试单班次任务数在限制内."""
        # 创建6个任务（在限制内）
        schedule = [
            {
                "order_id": f"order{i}",
                "nurse_id": "nurse1",
                "execution_time": f"{8 + i * 50 // 60}:{(i * 50) % 60}",
                "day_index": 0,
                "shift_type": "day",
            }
            for i in range(6)
        ]
        result = validate_solution(schedule, ConstraintGraph(), max_tasks_per_shift=8)
        assert result.is_valid is True

    def test_interval_constraint_violation(self):
        """测试执行间隔约束违反."""
        class MockOrder:
            def __init__(self, id, interval_hours):
                self.id = id
                self.interval_hours = interval_hours

        schedule = [
            {
                "order_id": "order1",
                "nurse_id": "nurse1",
                "execution_time": "08:00",
                "day_index": 0,
                "shift_type": "day",
            },
            {
                "order_id": "order1",
                "nurse_id": "nurse1",
                "execution_time": "10:00",  # Q4H 医嘱，间隔2小时 < 4小时要求
                "day_index": 0,
                "shift_type": "day",
            },
        ]
        orders = [MockOrder("order1", 4.0)]  # 4小时间隔
        result = validate_solution(schedule, ConstraintGraph(), orders=orders)
        assert result.is_valid is False
        assert any("间隔" in v and "小于" in v for v in result.hard_constraint_violations)

    def test_interval_constraint_ok(self):
        """测试执行间隔约束满足."""
        class MockOrder:
            def __init__(self, id, interval_hours):
                self.id = id
                self.interval_hours = interval_hours

        schedule = [
            {
                "order_id": "order1",
                "nurse_id": "nurse1",
                "execution_time": "08:00",
                "day_index": 0,
                "shift_type": "day",
            },
            {
                "order_id": "order1",
                "nurse_id": "nurse1",
                "execution_time": "12:30",  # 间隔4.5小时 > 4小时要求
                "day_index": 0,
                "shift_type": "day",
            },
        ]
        orders = [MockOrder("order1", 4.0)]
        result = validate_solution(schedule, ConstraintGraph(), orders=orders)
        assert result.is_valid is True

    def test_statistics_generation(self):
        """测试统计信息生成."""
        schedule = [
            {
                "order_id": "order1",
                "nurse_id": "nurse1",
                "execution_time": "08:00",
                "day_index": 0,
                "shift_type": "day",
            },
            {
                "order_id": "order2",
                "nurse_id": "nurse2",
                "execution_time": "08:00",
                "day_index": 0,
                "shift_type": "day",
            },
        ]
        result = validate_solution(schedule, ConstraintGraph())
        assert result.statistics["total_tasks"] == 2
        assert result.statistics["unique_nurses"] == 2
        assert result.statistics["unique_orders"] == 2


class TestGenerateValidationReport:
    """验证报告生成测试."""

    def test_generate_valid_report(self):
        """生成有效排班的报告."""
        result = ValidationResult()
        result.is_valid = True
        result.statistics = {
            "total_tasks": 10,
            "unique_nurses": 3,
            "unique_orders": 5,
        }

        report = generate_validation_report(result)
        assert "验证通过" in report
        assert "10" in report

    def test_generate_invalid_report(self):
        """生成无效排班的报告."""
        result = ValidationResult()
        result.is_valid = False
        result.add_hard_violation("护士超载")
        result.add_hard_violation("间隔不足")

        report = generate_validation_report(result)
        assert "验证失败" in report
        assert "护士超载" in report
        assert "2" in report  # 违反数量