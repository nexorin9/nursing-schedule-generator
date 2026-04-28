"""测试护士工作负载均衡约束"""
import pytest
from constraint_engine.workload_constraints import (
    calculate_workload,
    calculate_workload_stats,
    format_workload_report,
    get_nurse_workload,
    NurseWorkload
)
from constraint_engine.variables import ExecutionVariable


class TestCalculateWorkload:
    """测试 calculate_workload 函数"""

    def test_empty_variables(self):
        """测试空变量列表"""
        nurses = []
        result = calculate_workload([], nurses)
        assert result == {}

    def test_single_task(self):
        """测试单个任务"""
        variables = [
            ExecutionVariable(
                order_id="O001",
                patient_id="P001",
                nurse_id="N001",
                day_index=0,
                shift_type="day",
                execution_index=0
            )
        ]
        result = calculate_workload(variables, [])

        assert "N001" in result
        key = ("day", 0)
        assert key in result["N001"]
        assert result["N001"][key].task_count == 1

    def test_multiple_tasks_same_nurse_shift(self):
        """测试同一护士同一班次的多个任务"""
        variables = [
            ExecutionVariable(
                order_id=f"O{i:03d}",
                patient_id="P001",
                nurse_id="N001",
                day_index=0,
                shift_type="day",
                execution_index=i
            )
            for i in range(5)
        ]
        result = calculate_workload(variables, [])

        key = ("day", 0)
        assert result["N001"][key].task_count == 5

    def test_multiple_nurses(self):
        """测试多个护士"""
        variables = [
            ExecutionVariable(
                order_id="O001",
                patient_id="P001",
                nurse_id="N001",
                day_index=0,
                shift_type="day",
                execution_index=0
            ),
            ExecutionVariable(
                order_id="O002",
                patient_id="P002",
                nurse_id="N002",
                day_index=0,
                shift_type="day",
                execution_index=0
            )
        ]
        result = calculate_workload(variables, [])

        assert len(result) == 2
        assert result["N001"][("day", 0)].task_count == 1
        assert result["N002"][("day", 0)].task_count == 1

    def test_unassigned_nurse_ignored(self):
        """测试未分配护士的变量被忽略"""
        variables = [
            ExecutionVariable(
                order_id="O001",
                patient_id="P001",
                nurse_id=None,
                day_index=0,
                shift_type="day",
                execution_index=0
            )
        ]
        result = calculate_workload(variables, [])
        assert result == {}


class TestCalculateWorkloadStats:
    """测试 calculate_workload_stats 函数"""

    def test_empty_workload(self):
        """测试空工作负载"""
        result = calculate_workload_stats({})
        assert result["mean"] == 0.0
        assert result["max"] == 0
        assert result["min"] == 0
        assert result["std"] == 0.0
        assert result["total_tasks"] == 0

    def test_single_nurse(self):
        """测试单个护士"""
        workload_map = {
            "N001": {
                ("day", 0): NurseWorkload(
                    nurse_id="N001",
                    shift_type="day",
                    day_index=0,
                    task_count=5,
                    total_duration_minutes=150
                )
            }
        }
        result = calculate_workload_stats(workload_map)
        assert result["mean"] == 5.0
        assert result["max"] == 5
        assert result["min"] == 5
        assert result["std"] == 0.0
        assert result["total_tasks"] == 5

    def test_multiple_nurses(self):
        """测试多个护士"""
        workload_map = {
            "N001": {
                ("day", 0): NurseWorkload(
                    nurse_id="N001",
                    shift_type="day",
                    day_index=0,
                    task_count=3,
                    total_duration_minutes=90
                )
            },
            "N002": {
                ("day", 0): NurseWorkload(
                    nurse_id="N002",
                    shift_type="day",
                    day_index=0,
                    task_count=7,
                    total_duration_minutes=210
                )
            }
        }
        result = calculate_workload_stats(workload_map)
        assert result["mean"] == 5.0
        assert result["max"] == 7
        assert result["min"] == 3
        assert result["std"] == 2.8284271247461903
        assert result["total_tasks"] == 10


class TestFormatWorkloadReport:
    """测试 format_workload_report 函数"""

    def test_empty_report(self):
        """测试空报告"""
        result = format_workload_report({})
        assert "护士工作负载报告" in result

    def test_single_nurse_report(self):
        """测试单护士报告"""
        workload_map = {
            "N001": {
                ("day", 0): NurseWorkload(
                    nurse_id="N001",
                    shift_type="day",
                    day_index=0,
                    task_count=3,
                    total_duration_minutes=90
                )
            }
        }
        result = format_workload_report(workload_map)
        assert "N001" in result
        assert "3" in result
        assert "90" in result

    def test_multiple_nurses_report(self):
        """测试多护士报告"""
        workload_map = {
            "N001": {
                ("day", 0): NurseWorkload(
                    nurse_id="N001",
                    shift_type="day",
                    day_index=0,
                    task_count=3,
                    total_duration_minutes=90
                )
            },
            "N002": {
                ("evening", 0): NurseWorkload(
                    nurse_id="N002",
                    shift_type="evening",
                    day_index=0,
                    task_count=5,
                    total_duration_minutes=150
                )
            }
        }
        result = format_workload_report(workload_map)
        assert "N001" in result
        assert "N002" in result
        assert "day" in result
        assert "evening" in result


class TestGetNurseWorkload:
    """测试 get_nurse_workload 函数"""

    def test_existing_nurse(self):
        """测试获取存在的护士"""
        workload_map = {
            "N001": {
                ("day", 0): NurseWorkload(
                    nurse_id="N001",
                    shift_type="day",
                    day_index=0,
                    task_count=3,
                    total_duration_minutes=90
                )
            }
        }
        result = get_nurse_workload("N001", workload_map)
        assert ("day", 0) in result
        assert result[("day", 0)].task_count == 3

    def test_nonexistent_nurse(self):
        """测试获取不存在的护士"""
        result = get_nurse_workload("N999", {})
        assert result == {}