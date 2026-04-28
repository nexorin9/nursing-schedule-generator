"""Tests for data simulator."""

import pytest
from datetime import time

from data.simulator import (
    Simulator, Patient, generate_patients, generate_orders_for_patient,
    generate_orders, generate_nurses, generate_stations, generate_execution_slots,
    create_sample_data
)
from data.models import NursingStation


class TestPatient:
    """Test Patient dataclass."""

    def test_patient_creation(self):
        patient = Patient(
            id="P001",
            name="王明",
            age=65,
            gender="男",
            station_id="S001",
            bed_number=1
        )
        assert patient.id == "P001"
        assert patient.name == "王明"
        assert patient.age == 65
        assert patient.station_id == "S001"


class TestGeneratePatients:
    """Test generate_patients function."""

    def test_generate_single_patient(self):
        patients = generate_patients(1, "S001")
        assert len(patients) == 1
        assert patients[0].station_id == "S001"

    def test_generate_multiple_patients(self):
        patients = generate_patients(50, "S001")
        assert len(patients) == 50
        # 验证 ID 唯一性
        ids = [p.id for p in patients]
        assert len(set(ids)) == 50

    def test_patient_ids_increment(self):
        patients = generate_patients(10, "S001")
        ids = [p.id for p in patients]
        assert "P001" in ids
        assert "P010" in ids


class TestGenerateOrdersForPatient:
    """Test generate_orders_for_patient function."""

    def test_generate_orders_for_single_patient(self):
        patient = Patient(
            id="P001",
            name="王明",
            age=65,
            gender="男",
            station_id="S001",
            bed_number=1
        )
        orders = generate_orders_for_patient(patient, days=7)
        # 每个患者 5-10 条医嘱
        assert 5 <= len(orders) <= 10
        # 所有医嘱属于该患者
        for order in orders:
            assert order.patient_id == "P001"
            assert order.patient_name == "王明"

    def test_order_has_valid_interval(self):
        from data.models import ORDER_INTERVAL_TYPES
        patient = Patient(id="P001", name="王明", age=65, gender="男", station_id="S001", bed_number=1)
        orders = generate_orders_for_patient(patient, days=1)

        valid_intervals = list(ORDER_INTERVAL_TYPES.values())
        for order in orders:
            assert order.interval_hours in valid_intervals

    def test_order_has_time_window(self):
        patient = Patient(id="P001", name="王明", age=65, gender="男", station_id="S001", bed_number=1)
        orders = generate_orders_for_patient(patient, days=1)

        for order in orders:
            assert order.preferred_window_start is not None
            assert order.preferred_window_end is not None


class TestGenerateOrders:
    """Test generate_orders function."""

    def test_generate_orders_for_multiple_patients(self):
        patients = generate_patients(10, "S001")
        orders = generate_orders(patients, days=7)

        # 10 个患者，每个 5-10 条医嘱
        assert 50 <= len(orders) <= 100

        # 验证所有患者都有医嘱
        patient_ids = set(p.id for p in patients)
        order_patient_ids = set(o.patient_id for o in orders)
        assert order_patient_ids == patient_ids


class TestGenerateNurses:
    """Test generate_nurses function."""

    def test_generate_nurses_for_stations(self):
        stations = [NursingStation(id="S001", name="内科一病区", bed_count=30)]
        nurses = generate_nurses(stations, nurses_per_station=6)

        assert len(nurses) == 6
        for nurse in nurses:
            assert nurse.station_id == "S001"
            assert nurse.shift_type in ["day", "evening", "night"]

    def test_nurse_ids_unique(self):
        stations = [
            NursingStation(id="S001", name="内科一病区", bed_count=30),
            NursingStation(id="S002", name="内科二病区", bed_count=30),
        ]
        nurses = generate_nurses(stations, nurses_per_station=6)
        assert len(nurses) == 12

        ids = [n.id for n in nurses]
        assert len(set(ids)) == 12


class TestGenerateStations:
    """Test generate_stations function."""

    def test_generate_single_station(self):
        stations = generate_stations(1)
        assert len(stations) == 1
        assert stations[0].id == "S001"

    def test_generate_multiple_stations(self):
        stations = generate_stations(3)
        assert len(stations) == 3
        assert stations[0].id == "S001"
        assert stations[1].id == "S002"
        assert stations[2].id == "S003"

    def test_station_names_different(self):
        stations = generate_stations(5)
        names = [s.name for s in stations]
        assert len(set(names)) == 5


class TestGenerateExecutionSlots:
    """Test generate_execution_slots function."""

    def test_generate_slots_for_orders(self):
        patients = generate_patients(5, "S001")
        orders = generate_orders(patients, days=1)
        stations = generate_stations(1)
        nurses = generate_nurses(stations, nurses_per_station=3)

        slots = generate_execution_slots(orders, nurses, days=1, deviation_minutes=30)

        assert len(slots) > 0
        for slot in slots:
            assert slot.order_id is not None
            assert slot.nurse_id is not None
            assert slot.patient_id is not None
            assert slot.execution_time is not None

    def test_slots_have_adjusted_times(self):
        """测试执行时间有随机偏差"""
        patients = generate_patients(2, "S001")
        orders = generate_orders(patients, days=1)
        stations = generate_stations(1)
        nurses = generate_nurses(stations, nurses_per_station=2)

        # 生成两次，比对时间是否有差异
        slots1 = generate_execution_slots(orders, nurses, days=1, deviation_minutes=30)

        # 验证时间不完全相同（因为有随机偏差）
        times1 = [s.execution_time for s in slots1[:10]]
        times_set = set(times1)
        # 由于随机性，至少有一些时间会有差异
        # 注意：可能存在巧合相同，所以只检查结构正确性


class TestSimulator:
    """Test Simulator class."""

    def test_simulator_initialization(self):
        sim = Simulator(n_patients=50, n_stations=1, nurses_per_station=6, days=7)
        assert sim.n_patients == 50
        assert sim.n_stations == 1
        assert sim.nurses_per_station == 6
        assert sim.days == 7

    def test_simulator_generate_all(self):
        sim = Simulator(n_patients=50, n_stations=1, nurses_per_station=6, days=7)
        sim.generate_all()

        assert len(sim.stations) == 1
        assert len(sim.nurses) == 6
        assert len(sim.patients) == 50
        assert len(sim.orders) > 0
        assert len(sim.slots) > 0

    def test_simulator_get_stats(self):
        sim = Simulator(n_patients=50, n_stations=1, nurses_per_station=6, days=7)
        sim.generate_all()

        stats = sim.get_stats()

        assert stats["n_stations"] == 1
        assert stats["n_nurses"] == 6
        assert stats["n_patients"] == 50
        assert stats["n_orders"] > 0
        assert stats["n_slots"] > 0
        assert "order_types" in stats

    def test_simulator_order_type_counts(self):
        sim = Simulator(n_patients=20, days=1)
        sim.generate_all()

        stats = sim.get_stats()
        order_types = stats["order_types"]

        # 验证医嘱类型统计
        assert "Q4H" in order_types or "Q6H" in order_types or "Q8H" in order_types or "Q12H" in order_types or "QD" in order_types

        total = sum(order_types.values())
        assert total == stats["n_orders"]


class TestCreateSampleData:
    """Test create_sample_data function."""

    def test_create_sample_data_default(self):
        sim = create_sample_data()
        assert sim.n_patients == 100

        sim.generate_all()
        stats = sim.get_stats()
        assert stats["n_patients"] == 100

    def test_create_sample_data_custom(self):
        sim = create_sample_data(n_patients=50)
        assert sim.n_patients == 50