"""Tests for data models."""

import pytest
from datetime import time

from data.models import (
    Nurse, Shift, NursingStation, LongTermOrder,
    ExecutionSlot, ORDER_INTERVAL_TYPES
)
from data.shift_schedule import ShiftSchedule, HandoverPoint


class TestNurse:
    """Test Nurse model."""

    def test_nurse_creation(self):
        nurse = Nurse(
            id="N001",
            name="张三",
            station_id="S001",
            shift_type="day"
        )
        assert nurse.id == "N001"
        assert nurse.name == "张三"
        assert nurse.station_id == "S001"
        assert nurse.shift_type == "day"

    def test_nurse_hash(self):
        nurse1 = Nurse(id="N001", name="张三", station_id="S001", shift_type="day")
        nurse2 = Nurse(id="N001", name="张三", station_id="S001", shift_type="day")
        assert hash(nurse1) == hash(nurse2)


class TestShift:
    """Test Shift model."""

    def test_shift_creation(self):
        shift = Shift(
            type="day",
            start_time=time(8, 0),
            end_time=time(16, 0),
            handover_time=time(16, 0)
        )
        assert shift.type == "day"
        assert shift.get_duration_hours() == 8.0

    def test_shift_duration_overnight(self):
        """测试跨午夜的班次时长计算"""
        shift = Shift(
            type="night",
            start_time=time(0, 0),
            end_time=time(8, 0),
            handover_time=time(8, 0)
        )
        assert shift.get_duration_hours() == 8.0

    def test_is_time_in_shift_day(self):
        shift = Shift(
            type="day",
            start_time=time(8, 0),
            end_time=time(16, 0),
            handover_time=time(16, 0)
        )
        assert shift.is_time_in_shift(time(10, 0)) is True
        assert shift.is_time_in_shift(time(16, 0)) is False  # 交接点不含
        assert shift.is_time_in_shift(time(7, 59)) is False


class TestNursingStation:
    """Test NursingStation model."""

    def test_station_creation(self):
        station = NursingStation(
            id="S001",
            name="内科一病区",
            bed_count=30
        )
        assert station.id == "S001"
        assert len(station.nurses) == 0

    def test_add_nurse(self):
        station = NursingStation(id="S001", name="内科一病区", bed_count=30)
        nurse = Nurse(id="N001", name="张三", station_id="S001", shift_type="day")
        station.add_nurse(nurse)
        assert len(station.nurses) == 1
        assert station.get_nurse_by_id("N001") == nurse

    def test_get_nurse_by_id_not_found(self):
        station = NursingStation(id="S001", name="内科一病区", bed_count=30)
        assert station.get_nurse_by_id("N999") is None


class TestLongTermOrder:
    """Test LongTermOrder model."""

    def test_order_creation(self):
        order = LongTermOrder(
            id="O001",
            patient_id="P001",
            patient_name="王小明",
            drug_name="头孢克肟",
            dosage="0.1",
            unit="g",
            interval_hours=8,
            preferred_window_start=time(8, 0),
            preferred_window_end=time(10, 0)
        )
        assert order.id == "O001"
        assert order.interval_hours == 8

    def test_interval_timedelta(self):
        order = LongTermOrder(
            id="O001",
            patient_id="P001",
            patient_name="王小明",
            drug_name="头孢克肟",
            dosage="0.1",
            unit="g",
            interval_hours=6,
            preferred_window_start=time(8, 0),
            preferred_window_end=time(10, 0)
        )
        delta = order.get_interval_timedelta()
        assert delta.total_seconds() == 6 * 3600

    def test_execution_time_valid(self):
        order = LongTermOrder(
            id="O001",
            patient_id="P001",
            patient_name="王小明",
            drug_name="头孢克肟",
            dosage="0.1",
            unit="g",
            interval_hours=8,
            preferred_window_start=time(8, 0),
            preferred_window_end=time(10, 0)
        )
        assert order.is_execution_time_valid(time(9, 0)) is True
        assert order.is_execution_time_valid(time(7, 0)) is False
        assert order.is_execution_time_valid(time(11, 0)) is False

    def test_order_interval_types(self):
        assert ORDER_INTERVAL_TYPES["Q4H"] == 4
        assert ORDER_INTERVAL_TYPES["BID"] == 2
        assert ORDER_INTERVAL_TYPES["TID"] == 3


class TestExecutionSlot:
    """Test ExecutionSlot model."""

    def test_slot_creation(self):
        slot = ExecutionSlot(
            order_id="O001",
            nurse_id="N001",
            patient_id="P001",
            execution_time=time(9, 0),
            duration_minutes=15
        )
        assert slot.order_id == "O001"
        assert slot.duration_minutes == 15

    def test_slot_to_dict(self):
        slot = ExecutionSlot(
            order_id="O001",
            nurse_id="N001",
            patient_id="P001",
            execution_time=time(9, 0)
        )
        d = slot.to_dict()
        assert d["order_id"] == "O001"
        assert d["execution_time"] == "09:00"


class TestShiftSchedule:
    """Test ShiftSchedule model."""

    def test_create_8h_three_shift(self):
        schedule = ShiftSchedule.create_8h_three_shift()
        assert schedule.name == "8小时三班倒"
        assert len(schedule.shifts) == 3

        day_shift = schedule.get_shift_by_type("day")
        assert day_shift is not None
        assert day_shift.start_time == time(8, 0)
        assert day_shift.end_time == time(16, 0)

    def test_create_12h_two_shift(self):
        schedule = ShiftSchedule.create_12h_two_shift()
        assert schedule.name == "12小时两班倒"
        assert len(schedule.shifts) == 2

    def test_get_shift_at_time(self):
        schedule = ShiftSchedule.create_8h_three_shift()
        shift = schedule.get_shift_at_time(time(10, 0))
        assert shift is not None
        assert shift.type == "day"

        # 16:00 是 evening shift 的开始时间，属于 evening shift
        shift = schedule.get_shift_at_time(time(16, 0))
        assert shift is not None
        assert shift.type == "evening"

        # 23:59 在 evening shift 内
        shift = schedule.get_shift_at_time(time(23, 59))
        assert shift is not None
        assert shift.type == "evening"

        # 00:00 是 night shift 的开始时间，属于 night shift
        shift = schedule.get_shift_at_time(time(0, 0))
        assert shift is not None
        assert shift.type == "night"

    def test_get_all_handover_times(self):
        schedule = ShiftSchedule.create_8h_three_shift()
        handover_times = schedule.get_all_handover_times()
        assert time(16, 0) in handover_times
        assert time(0, 0) in handover_times  # 24:00 = 00:00
        assert time(8, 0) in handover_times

    def test_to_dict(self):
        schedule = ShiftSchedule.create_8h_three_shift()
        d = schedule.to_dict()
        assert d["name"] == "8小时三班倒"
        assert len(d["shifts"]) == 3
        assert len(d["handover_points"]) == 3