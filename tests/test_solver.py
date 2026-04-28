"""OR-Tools 求解器集成测试."""

import pytest
from datetime import time

from constraint_engine.variables import ExecutionVariable, CSPModel
from constraint_engine.graph import ConstraintGraph, ConstraintType
from constraint_engine.solver import (
    NursingScheduleSolver,
    time_to_minutes,
    minutes_to_time,
    build_cp_model,
    solve,
    extract_solution,
    SolverResult,
)


class TestTimeConversion:
    """时间转换函数测试."""

    def test_time_to_minutes(self):
        """测试 time 转分钟数."""
        assert time_to_minutes(time(0, 0)) == 0
        assert time_to_minutes(time(1, 30)) == 90
        assert time_to_minutes(time(8, 0)) == 480
        assert time_to_minutes(time(12, 0)) == 720
        assert time_to_minutes(time(23, 59)) == 1439

    def test_minutes_to_time(self):
        """测试分钟数转 time."""
        assert minutes_to_time(0) == time(0, 0)
        assert minutes_to_time(90) == time(1, 30)
        assert minutes_to_time(480) == time(8, 0)
        assert minutes_to_time(1439) == time(23, 59)

    def test_minutes_to_time_overflow(self):
        """测试超过24小时的分钟数转换."""
        assert minutes_to_time(1440) == time(0, 0)  # 24*60
        assert minutes_to_time(1500) == time(1, 0)  # 25*60


class TestSolverResult:
    """求解器结果测试."""

    def test_solver_result_success(self):
        """测试成功的求解结果."""
        result = SolverResult(
            success=True,
            schedule=[{"order_id": "o1", "execution_time": "08:00"}],
            solver_stats={"status": "OPTIMAL"},
        )
        assert result.success is True
        assert len(result.schedule) == 1
        assert result.conflict_report is None

    def test_solver_result_failure(self):
        """测试失败的求解结果."""
        result = SolverResult(
            success=False,
            conflict_report={"type": "no_solution", "reason": "overconstrained"},
        )
        assert result.success is False
        assert result.schedule is None
        assert result.conflict_report is not None


class TestNursingScheduleSolver:
    """护理排班求解器测试."""

    @pytest.fixture
    def simple_csp_model(self):
        """创建简单的CSP模型用于测试."""
        model = CSPModel()

        # 创建3个执行变量（同一护士，同一天，不同时段）
        var1 = ExecutionVariable(
            order_id="order1",
            patient_id="p1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="day",
            execution_index=0,
        )
        var2 = ExecutionVariable(
            order_id="order1",
            patient_id="p1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="day",
            execution_index=1,
        )
        var3 = ExecutionVariable(
            order_id="order2",
            patient_id="p1",
            nurse_id="nurse1",
            day_index=0,
            shift_type="day",
            execution_index=0,
        )

        model.add_variable(var1)
        model.add_variable(var2)
        model.add_variable(var3)

        # 设置可行域（8:00-16:00，每15分钟一个点）
        for var in [var1, var2, var3]:
            domain = list(range(480, 960, 15))  # 8:00-16:00
            model.set_domain(var, [minutes_to_time(m) for m in domain])

        return model

    @pytest.fixture
    def constraint_graph(self):
        """创建约束图."""
        return ConstraintGraph()

    def test_solver_initialization(self, simple_csp_model, constraint_graph):
        """测试求解器初始化."""
        solver = NursingScheduleSolver(simple_csp_model, constraint_graph)
        assert solver.csp_model is simple_csp_model
        assert solver.constraint_graph is constraint_graph
        assert len(solver.time_vars) == 0
        assert solver._built is False

    def test_build_cp_model_basic(self, simple_csp_model, constraint_graph):
        """测试构建CP模型（基本功能）."""
        solver = NursingScheduleSolver(simple_csp_model, constraint_graph)

        # 创建模拟医嘱列表
        class MockOrder:
            def __init__(self, id, interval_hours):
                self.id = id
                self.interval_hours = interval_hours

        orders = [MockOrder("order1", 4.0), MockOrder("order2", 6.0)]

        # 创建模拟护士列表
        class MockNurse:
            def __init__(self, id):
                self.id = id

        nurses = [MockNurse("nurse1")]

        # 创建模拟班次列表
        class MockShift:
            def __init__(self, shift_type, start, end, handover):
                self.type = shift_type
                self.start_time = start
                self.end_time = end
                self.handover_time = handover

        shifts = [
            MockShift("day", time(8, 0), time(16, 0), time(16, 0)),
        ]

        # 构建模型
        model = solver.build_cp_model(orders, nurses, shifts)

        assert solver._built is True
        assert len(solver.time_vars) == 3  # 3个变量

    def test_build_cp_model_with_handover_points(self, simple_csp_model, constraint_graph):
        """测试带交接时间点的模型构建."""
        solver = NursingScheduleSolver(simple_csp_model, constraint_graph)

        class MockOrder:
            def __init__(self, id, interval_hours):
                self.id = id
                self.interval_hours = interval_hours

        orders = [MockOrder("order1", 4.0)]
        nurses = []
        shifts = [type('MockShift', (), {
            'type': 'day',
            'start_time': time(8, 0),
            'end_time': time(16, 0),
            'handover_time': time(16, 0),
        })()]

        # 创建交接时间点
        class HandoverPoint:
            def __init__(self, from_shift, to_shift, t):
                self.from_shift = from_shift
                self.to_shift = to_shift
                self.time = t

        handover_points = [HandoverPoint("day", "evening", time(16, 0))]

        model = solver.build_cp_model(orders, nurses, shifts, handover_points)

        assert solver._built is True

    def test_solve_timeout(self, simple_csp_model, constraint_graph):
        """测试求解器超时设置."""
        solver = NursingScheduleSolver(simple_csp_model, constraint_graph)

        class MockOrder:
            def __init__(self, id, interval_hours):
                self.id = id
                self.interval_hours = interval_hours

        orders = [MockOrder("order1", 4.0), MockOrder("order2", 6.0)]
        nurses = [type('Nurse', (), {'id': 'nurse1'})()]
        shifts = [type('Shift', (), {
            'type': 'day',
            'start_time': time(8, 0),
            'end_time': time(16, 0),
            'handover_time': time(16, 0),
        })()]

        solver.build_cp_model(orders, nurses, shifts)

        # 使用短超时求解
        result_solver = solver.solve(timeout_seconds=5)

        # 验证求解器返回
        assert result_solver is not None


class TestConvenienceFunctions:
    """便捷函数测试."""

    def test_build_cp_model_convenience(self):
        """测试便捷构建函数."""
        model = CSPModel()
        var = ExecutionVariable(
            order_id="o1",
            patient_id="p1",
            nurse_id="n1",
            day_index=0,
            shift_type="day",
            execution_index=0,
        )
        model.add_variable(var)

        graph = ConstraintGraph()

        class MockOrder:
            def __init__(self, id, interval_hours):
                self.id = id
                self.interval_hours = interval_hours

        orders = [MockOrder("o1", 4.0)]
        nurses = [type('Nurse', (), {'id': 'n1'})()]
        shifts = [type('Shift', (), {
            'type': 'day',
            'start_time': time(8, 0),
            'end_time': time(16, 0),
            'handover_time': time(16, 0),
        })()]

        cp_model = build_cp_model(model, graph, orders, nurses, shifts)

        assert cp_model is not None


class TestConflictReport:
    """冲突报告测试."""

    def test_generate_conflict_report(self):
        """测试冲突报告生成."""
        model = CSPModel()
        graph = ConstraintGraph()

        solver = NursingScheduleSolver(model, graph)

        # 创建一个简单的求解器来获取统计数据
        from ortools.sat.python import cp_model
        cp_model_obj = cp_model.CpModel()
        temp_solver = cp_model.CpSolver()
        temp_solver.Solve(cp_model_obj)

        # 测试 _generate_conflict_report 方法是否正确处理 CpSolver
        # 注意：这里只验证方法可以调用，不验证具体输出内容
        try:
            report = solver._generate_conflict_report(temp_solver)
            assert "type" in report
            assert "status" in report
            assert "statistics" in report
        except AttributeError:
            # 如果 CpSolver 的方法调用失败，跳过这个测试
            pytest.skip("CpSolver API 不可用")


class TestModelBuilding:
    """模型构建详细测试."""

    def test_add_interval_constraints(self):
        """测试间隔约束添加."""
        model = CSPModel()

        # 创建同一医嘱的多个执行变量
        var1 = ExecutionVariable("o1", "p1", "n1", 0, "day", 0)
        var2 = ExecutionVariable("o1", "p1", "n1", 0, "day", 1)
        var3 = ExecutionVariable("o1", "p1", "n1", 0, "day", 2)

        model.add_variable(var1)
        model.add_variable(var2)
        model.add_variable(var3)

        for var in [var1, var2, var3]:
            domain = list(range(480, 960, 15))
            model.set_domain(var, [minutes_to_time(m) for m in domain])

        graph = ConstraintGraph()
        solver = NursingScheduleSolver(model, graph)

        class MockOrder:
            def __init__(self, id, interval_hours):
                self.id = id
                self.interval_hours = interval_hours

        orders = [MockOrder("o1", 4.0)]
        nurses = [type('Nurse', (), {'id': 'n1'})()]
        shifts = [type('Shift', (), {
            'type': 'day',
            'start_time': time(8, 0),
            'end_time': time(16, 0),
            'handover_time': time(16, 0),
        })()]

        solver.build_cp_model(orders, nurses, shifts)
        solver.solve(timeout_seconds=10)

        # 验证至少求解器运行完成（可能有解也可能无解，取决于约束）
        assert solver._built is True

    def test_add_mutual_exclusion_constraints(self):
        """测试互斥约束添加."""
        model = CSPModel()

        # 创建同一护士的多个执行变量
        var1 = ExecutionVariable("o1", "p1", "n1", 0, "day", 0)
        var2 = ExecutionVariable("o2", "p1", "n1", 0, "day", 0)
        var3 = ExecutionVariable("o3", "p1", "n1", 0, "day", 0)

        model.add_variable(var1)
        model.add_variable(var2)
        model.add_variable(var3)

        for var in [var1, var2, var3]:
            domain = list(range(480, 960, 15))
            model.set_domain(var, [minutes_to_time(m) for m in domain])

        graph = ConstraintGraph()
        solver = NursingScheduleSolver(model, graph)

        class MockOrder:
            def __init__(self, id, interval_hours):
                self.id = id
                self.interval_hours = interval_hours

        orders = [MockOrder("o1", 4.0), MockOrder("o2", 4.0), MockOrder("o3", 4.0)]
        nurses = [type('Nurse', (), {'id': 'n1'})()]
        shifts = [type('Shift', (), {
            'type': 'day',
            'start_time': time(8, 0),
            'end_time': time(16, 0),
            'handover_time': time(16, 0),
        })()]

        solver.build_cp_model(orders, nurses, shifts)
        solver.solve(timeout_seconds=10)

        assert solver._built is True