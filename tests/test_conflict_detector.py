"""冲突检测器测试."""

import pytest
from datetime import time

from constraint_engine.conflict_detector import (
    Conflict,
    detect_shift_conflicts,
    detect_interval_conflicts,
    detect_workload_conflicts,
    detect_mutual_exclusion_conflicts,
    detect_all_conflicts,
    generate_conflict_summary,
)


class MockShift:
    """模拟班次"""
    def __init__(self, shift_type, start_time, end_time, handover_time):
        self.type = shift_type
        self.start_time = start_time
        self.end_time = end_time
        self.handover_time = handover_time


class MockOrder:
    """模拟医嘱"""
    def __init__(self, id, interval_hours=4.0):
        self.id = id
        self.interval_hours = interval_hours


class MockNurse:
    """模拟护士"""
    def __init__(self, id, name="护士"):
        self.id = id
        self.name = name


class TestConflictDataclass:
    """Conflict 数据类测试"""

    def test_conflict_creation(self):
        """测试冲突对象创建"""
        conflict = Conflict(
            conflict_type="shift",
            severity="hard",
            description="测试冲突",
            nurse_id="nurse1",
            day_index=0,
        )
        assert conflict.conflict_type == "shift"
        assert conflict.severity == "hard"
        assert conflict.description == "测试冲突"
        assert conflict.nurse_id == "nurse1"

    def test_conflict_to_dict(self):
        """测试冲突转换为字典"""
        conflict = Conflict(
            conflict_type="interval",
            severity="hard",
            description="间隔不足",
            order_id="order1",
            details={"actual": 120, "required": 240},
        )
        d = conflict.to_dict()
        assert d["type"] == "interval"
        assert d["severity"] == "hard"
        assert d["order_id"] == "order1"
        assert d["details"]["actual"] == 120


class TestDetectShiftConflicts:
    """班次冲突检测测试"""

    def test_no_conflicts_valid_schedule(self):
        """有效排班无冲突"""
        shifts = [
            MockShift("day", time(8, 0), time(16, 0), time(16, 0)),
            MockShift("evening", time(16, 0), time(23, 59), time(23, 59)),
        ]
        handover_points = [
            type("HandoverPoint", (), {"time": time(16, 0), "from_shift": "day", "to_shift": "evening"})(),
            type("HandoverPoint", (), {"time": time(0, 0), "from_shift": "evening", "to_shift": "night"})(),
        ]

        schedule = [
            {"nurse_id": "nurse1", "shift_type": "day", "day_index": 0, "execution_time": "10:00", "order_id": "order1"},
            {"nurse_id": "nurse1", "shift_type": "day", "day_index": 0, "execution_time": "12:00", "order_id": "order2"},
        ]

        conflicts = detect_shift_conflicts(schedule, shifts, handover_points, max_tasks_per_shift=8)
        # 任务在班次内且无跨越交接点，无冲突
        assert len(conflicts) == 0

    def test_task_exceeding_shift_boundary(self):
        """检测超出班次边界的任务"""
        shifts = [
            MockShift("day", time(8, 0), time(16, 0), time(16, 0)),
        ]
        handover_points = [
            type("HandoverPoint", (), {"time": time(16, 0), "from_shift": "day", "to_shift": "evening"})(),
        ]

        # 任务时间 17:00 超出 day 班范围 (08:00-16:00)
        schedule = [
            {"nurse_id": "nurse1", "shift_type": "day", "day_index": 0, "execution_time": "17:00", "order_id": "order1"},
        ]

        conflicts = detect_shift_conflicts(schedule, shifts, handover_points)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == "shift"
        assert conflicts[0].severity == "hard"
        assert "超出班次范围" in conflicts[0].description

    def test_task_on_handover_point(self):
        """检测落在交接时间点的任务"""
        shifts = [
            MockShift("day", time(8, 0), time(16, 0), time(16, 0)),
            MockShift("evening", time(16, 0), time(23, 59), time(23, 59)),
        ]
        handover_points = [
            type("HandoverPoint", (), {"time": time(16, 0), "from_shift": "day", "to_shift": "evening"})(),
        ]

        # 任务时间正好在交接点 16:00
        schedule = [
            {"nurse_id": "nurse1", "shift_type": "day", "day_index": 0, "execution_time": "16:00", "order_id": "order1"},
        ]

        conflicts = detect_shift_conflicts(schedule, shifts, handover_points)
        assert len(conflicts) == 2
        # 16:00 同时触发两个冲突：超出班次范围（在16:00结束）和落在交接点
        conflict_descriptions = [c.description for c in conflicts]
        assert any("交接时间点" in d for d in conflict_descriptions)

    def test_max_tasks_per_shift_exceeded(self):
        """检测单班次任务数超限"""
        shifts = [
            MockShift("day", time(8, 0), time(16, 0), time(16, 0)),
        ]
        handover_points = [
            type("HandoverPoint", (), {"time": time(16, 0), "from_shift": "day", "to_shift": "evening"})(),
        ]

        # 创建9个任务（超过默认8个上限）
        schedule = [
            {
                "nurse_id": "nurse1",
                "shift_type": "day",
                "day_index": 0,
                "execution_time": f"{8 + i}:00",
                "order_id": f"order{i}",
            }
            for i in range(9)
        ]

        conflicts = detect_shift_conflicts(schedule, shifts, handover_points, max_tasks_per_shift=8)
        workload_conflicts = [c for c in conflicts if c.conflict_type == "workload"]
        assert len(workload_conflicts) == 1
        assert "超过上限" in workload_conflicts[0].description

    def test_multiple_nurses_shift_conflicts(self):
        """检测多个护士的班次冲突"""
        shifts = [
            MockShift("day", time(8, 0), time(16, 0), time(16, 0)),
        ]
        handover_points = [
            type("HandoverPoint", (), {"time": time(16, 0), "from_shift": "day", "to_shift": "evening"})(),
        ]

        # 护士1在有效时间，护士2超出范围
        schedule = [
            {"nurse_id": "nurse1", "shift_type": "day", "day_index": 0, "execution_time": "10:00", "order_id": "order1"},
            {"nurse_id": "nurse2", "shift_type": "day", "day_index": 0, "execution_time": "17:00", "order_id": "order2"},
        ]

        conflicts = detect_shift_conflicts(schedule, shifts, handover_points)
        assert len(conflicts) == 1
        assert conflicts[0].nurse_id == "nurse2"


class TestDetectIntervalConflicts:
    """间隔冲突检测测试"""

    def test_interval_ok(self):
        """间隔满足要求"""
        orders = [MockOrder("order1", 4.0)]

        schedule = [
            {"order_id": "order1", "nurse_id": "nurse1", "execution_time": "08:00", "day_index": 0, "shift_type": "day"},
            {"order_id": "order1", "nurse_id": "nurse1", "execution_time": "12:30", "day_index": 0, "shift_type": "day"},
        ]

        conflicts = detect_interval_conflicts(schedule, orders, allowed_deviation_minutes=15)
        assert len(conflicts) == 0

    def test_interval_violation(self):
        """检测间隔不足"""
        orders = [MockOrder("order1", 4.0)]

        # 间隔2小时，小于要求的4小时
        schedule = [
            {"order_id": "order1", "nurse_id": "nurse1", "execution_time": "08:00", "day_index": 0, "shift_type": "day"},
            {"order_id": "order1", "nurse_id": "nurse1", "execution_time": "10:00", "day_index": 0, "shift_type": "day"},
        ]

        conflicts = detect_interval_conflicts(schedule, orders, allowed_deviation_minutes=15)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == "interval"
        assert conflicts[0].severity == "hard"

    def test_multiple_orders_interval_conflicts(self):
        """多医嘱间隔冲突"""
        orders = [
            MockOrder("order1", 4.0),
            MockOrder("order2", 6.0),
        ]

        schedule = [
            {"order_id": "order1", "nurse_id": "nurse1", "execution_time": "08:00", "day_index": 0, "shift_type": "day"},
            {"order_id": "order1", "nurse_id": "nurse1", "execution_time": "11:00", "day_index": 0, "shift_type": "day"},  # 3小时间隔 < 4小时
            {"order_id": "order2", "nurse_id": "nurse1", "execution_time": "08:00", "day_index": 0, "shift_type": "day"},
            {"order_id": "order2", "nurse_id": "nurse1", "execution_time": "12:00", "day_index": 0, "shift_type": "day"},  # 4小时间隔 < 6小时
        ]

        conflicts = detect_interval_conflicts(schedule, orders, allowed_deviation_minutes=15)
        assert len(conflicts) == 2


class TestDetectWorkloadConflicts:
    """工作负载冲突检测测试"""

    def test_balanced_workload(self):
        """工作负载均衡"""
        nurses = [MockNurse("nurse1"), MockNurse("nurse2"), MockNurse("nurse3")]

        schedule = [
            {"nurse_id": "nurse1", "order_id": "order1"},
            {"nurse_id": "nurse2", "order_id": "order2"},
            {"nurse_id": "nurse3", "order_id": "order3"},
        ]

        conflicts = detect_workload_conflicts(schedule, nurses, max_tasks_per_shift=8, max_workload_diff=3)
        # 3个护士各1个任务，差异为0，无冲突
        workload_conflicts = [c for c in conflicts if c.conflict_type == "workload"]
        assert len(workload_conflicts) == 0

    def test_unbalanced_workload(self):
        """检测工作负载不均衡"""
        nurses = [MockNurse("nurse1"), MockNurse("nurse2")]

        schedule = [
            {"nurse_id": "nurse1", "order_id": f"order{i}"} for i in range(8)
        ] + [
            {"nurse_id": "nurse2", "order_id": f"order{i}"} for i in range(8, 10)
        ]

        conflicts = detect_workload_conflicts(schedule, nurses, max_tasks_per_shift=8, max_workload_diff=3)
        workload_conflicts = [c for c in conflicts if c.conflict_type == "workload"]
        assert len(workload_conflicts) == 1
        assert "差异过大" in workload_conflicts[0].description

    def test_overloaded_nurse(self):
        """检测护士过载"""
        nurses = [MockNurse("nurse1")]

        # 20个任务，远超 max_tasks_per_shift * 2 = 16
        schedule = [
            {"nurse_id": "nurse1", "order_id": f"order{i}"} for i in range(20)
        ]

        conflicts = detect_workload_conflicts(schedule, nurses, max_tasks_per_shift=8)
        warning_conflicts = [c for c in conflicts if c.severity == "warning"]
        assert len(warning_conflicts) >= 1


class TestDetectMutualExclusionConflicts:
    """互斥冲突检测测试"""

    def test_no_mutual_exclusion_conflict(self):
        """无互斥冲突"""
        exclusive_pairs = [("order1", "order2")]

        schedule = [
            {"order_id": "order1", "execution_time": "08:00", "day_index": 0, "shift_type": "day"},
            {"order_id": "order2", "execution_time": "08:30", "day_index": 0, "shift_type": "day"},  # 间隔30分钟
        ]

        conflicts = detect_mutual_exclusion_conflicts(schedule, exclusive_pairs)
        assert len(conflicts) == 0

    def test_mutual_exclusion_violation(self):
        """检测互斥冲突"""
        exclusive_pairs = [("order1", "order2")]

        # 两个互斥医嘱在同一时刻执行
        schedule = [
            {"order_id": "order1", "execution_time": "08:00", "day_index": 0, "shift_type": "day"},
            {"order_id": "order2", "execution_time": "08:00", "day_index": 0, "shift_type": "day"},
        ]

        conflicts = detect_mutual_exclusion_conflicts(schedule, exclusive_pairs)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == "mutual_exclusion"
        assert conflicts[0].severity == "hard"

    def test_empty_exclusive_pairs(self):
        """无互斥对定义"""
        schedule = [
            {"order_id": "order1", "execution_time": "08:00", "day_index": 0, "shift_type": "day"},
        ]

        conflicts = detect_mutual_exclusion_conflicts(schedule, None)
        assert len(conflicts) == 0


class TestDetectAllConflicts:
    """综合冲突检测测试"""

    def test_detect_all_conflicts(self):
        """检测所有类型冲突"""
        shifts = [
            MockShift("day", time(8, 0), time(16, 0), time(16, 0)),
        ]
        handover_points = [
            type("HandoverPoint", (), {"time": time(16, 0), "from_shift": "day", "to_shift": "evening"})(),
        ]
        orders = [MockOrder("order1", 4.0)]
        nurses = [MockNurse("nurse1")]
        exclusive_pairs = [("order1", "order2")]

        schedule = [
            # 班次冲突：超出范围
            {"nurse_id": "nurse1", "order_id": "order1", "shift_type": "day", "day_index": 0, "execution_time": "17:00"},
            # 间隔冲突
            {"nurse_id": "nurse1", "order_id": "order1", "shift_type": "day", "day_index": 0, "execution_time": "08:00"},
            {"nurse_id": "nurse1", "order_id": "order1", "shift_type": "day", "day_index": 0, "execution_time": "10:00"},
        ]

        conflicts = detect_all_conflicts(
            schedule, shifts, handover_points, orders, nurses, exclusive_pairs
        )

        conflict_types = set(c.conflict_type for c in conflicts)
        assert "shift" in conflict_types
        assert "interval" in conflict_types


class TestGenerateConflictSummary:
    """冲突摘要生成测试"""

    def test_no_conflicts_summary(self):
        """无冲突时生成肯定摘要"""
        summary = generate_conflict_summary([])
        assert "未检测到冲突" in summary
        assert "✓" in summary

    def test_conflicts_summary_format(self):
        """冲突摘要格式正确"""
        conflicts = [
            Conflict("shift", "hard", "班次边界超出", nurse_id="nurse1"),
            Conflict("interval", "hard", "间隔不足", order_id="order1"),
            Conflict("workload", "soft", "工作量不均", nurse_id="nurse1"),
        ]

        summary = generate_conflict_summary(conflicts)

        assert "3 个冲突" in summary
        assert "班次冲突" in summary
        assert "间隔冲突" in summary
        assert "工作量冲突" in summary
        assert "2 硬约束违反" in summary
        assert "1 软约束违反" in summary

    def test_conflicts_summary_sorted_by_severity(self):
        """冲突按严重程度排序输出"""
        conflicts = [
            Conflict("workload", "soft", "软约束违反"),
            Conflict("shift", "hard", "硬约束违反"),
            Conflict("workload", "warning", "警告"),
        ]

        summary = generate_conflict_summary(conflicts)
        lines = summary.split("\n")

        # 找到 workload 部分，验证顺序
        hard_idx = next(i for i, l in enumerate(lines) if "硬约束违反" in l)
        soft_idx = next(i for i, l in enumerate(lines) if "软约束违反" in l)

        # 硬约束违反应该在软约束违反之前显示（在各自的类型分组内）
