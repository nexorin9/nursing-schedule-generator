"""Shared pytest fixtures for the nursing schedule generator tests."""

import pytest
from datetime import time
from click.testing import CliRunner

from data.simulator import (
    Simulator, Patient, generate_patients, generate_orders,
    generate_nurses, generate_stations, create_sample_data
)
from data.models import (
    Nurse, Shift, NursingStation, LongTermOrder,
    ExecutionSlot, ORDER_INTERVAL_TYPES
)
from data.shift_schedule import ShiftSchedule, HandoverPoint
from cli.main import cli


# ---------------------------------------------------------------------------
# CLI fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def cli_runner():
    """Provide a Click CliRunner for CLI testing."""
    return CliRunner()


@pytest.fixture
def invoke_cli(cli_runner):
    """Factory to invoke CLI commands with the runner."""
    def _invoke(args):
        return cli_runner.invoke(cli, args)
    return _invoke


# ---------------------------------------------------------------------------
# Data model fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_nurse():
    """Provide a sample Nurse instance."""
    return Nurse(id="N001", name="张三", station_id="S001", shift_type="day")


@pytest.fixture
def sample_nurses():
    """Provide a list of sample Nurse instances."""
    return [
        Nurse(id="N001", name="张三", station_id="S001", shift_type="day"),
        Nurse(id="N002", name="李四", station_id="S001", shift_type="day"),
        Nurse(id="N003", name="王五", station_id="S001", shift_type="evening"),
        Nurse(id="N004", name="赵六", station_id="S001", shift_type="evening"),
        Nurse(id="N005", name="孙七", station_id="S001", shift_type="night"),
        Nurse(id="N006", name="周八", station_id="S001", shift_type="night"),
    ]


@pytest.fixture
def sample_patient():
    """Provide a sample Patient instance."""
    return Patient(
        id="P001",
        name="王小明",
        age=65,
        gender="男",
        station_id="S001",
        bed_number=1
    )


@pytest.fixture
def sample_station():
    """Provide a sample NursingStation instance."""
    return NursingStation(id="S001", name="内科一病区", bed_count=30)


@pytest.fixture
def sample_shift():
    """Provide a sample day Shift instance."""
    return Shift(
        type="day",
        start_time=time(8, 0),
        end_time=time(16, 0),
        handover_time=time(16, 0)
    )


@pytest.fixture
def sample_order(sample_patient):
    """Provide a sample LongTermOrder instance."""
    return LongTermOrder(
        id="O001",
        patient_id=sample_patient.id,
        patient_name=sample_patient.name,
        drug_name="头孢克肟",
        dosage="0.1",
        unit="g",
        interval_hours=8,
        preferred_window_start=time(8, 0),
        preferred_window_end=time(10, 0)
    )


@pytest.fixture
def sample_execution_slot(sample_nurse, sample_patient, sample_order):
    """Provide a sample ExecutionSlot instance."""
    return ExecutionSlot(
        order_id=sample_order.id,
        nurse_id=sample_nurse.id,
        patient_id=sample_patient.id,
        execution_time=time(9, 0),
        duration_minutes=15
    )


@pytest.fixture
def sample_shift_schedule():
    """Provide a sample 8-hour three-shift schedule."""
    return ShiftSchedule.create_8h_three_shift()


# ---------------------------------------------------------------------------
# Simulator fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def small_simulator():
    """Provide a Simulator with small test data."""
    return Simulator(n_patients=10, n_stations=1, nurses_per_station=3, days=1)


@pytest.fixture
def medium_simulator():
    """Provide a Simulator with medium test data."""
    return Simulator(n_patients=50, n_stations=1, nurses_per_station=6, days=7)


@pytest.fixture
def generated_small_sim(small_simulator):
    """Provide a pre-generated small simulator."""
    sim = small_simulator
    sim.generate_all()
    return sim


@pytest.fixture
def generated_medium_sim(medium_simulator):
    """Provide a pre-generated medium simulator."""
    sim = medium_simulator
    sim.generate_all()
    return sim


# ---------------------------------------------------------------------------
# Fixture factories (return functions that create data)
# ---------------------------------------------------------------------------

@pytest.fixture
def make_patients():
    """Return a factory function to generate patients."""
    def _make(n=10, station_id="S001"):
        return generate_patients(n, station_id)
    return _make


@pytest.fixture
def make_orders():
    """Return a factory function to generate orders."""
    def _make(patients, days=7):
        return generate_orders(patients, days)
    return _make


@pytest.fixture
def make_nurses():
    """Return a factory function to generate nurses."""
    def _make(stations, nurses_per_station=6):
        return generate_nurses(stations, nurses_per_station)
    return _make


@pytest.fixture
def make_stations():
    """Return a factory function to generate stations."""
    def _make(n=1):
        return generate_stations(n)
    return _make


@pytest.fixture
def sample_data():
    """Provide sample data dict with stations, nurses, patients, orders."""
    sim = create_sample_data()
    sim.generate_all()
    return {
        "stations": sim.stations,
        "nurses": sim.nurses,
        "patients": sim.patients,
        "orders": sim.orders,
        "slots": sim.slots,
    }
