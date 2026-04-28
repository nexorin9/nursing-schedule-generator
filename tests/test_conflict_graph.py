"""Tests for conflict graph visualization."""

import pytest
from visual.conflict_graph import build_conflict_graph, render_conflict_graph_html, generate_and_save


class TestConflictGraph:
    """Test conflict graph visualization."""

    def test_build_empty_graph(self):
        """Test building graph with no constraints."""
        graph = build_conflict_graph([], [])
        assert graph["nodes"] == []
        assert graph["edges"] == []
        assert graph["statistics"]["total_nodes"] == 0

    def test_build_graph_with_slots(self):
        """Test building graph with execution slots."""
        slots = [
            {"order_id": "O001", "execution_index": 0, "patient_id": "P001", "nurse_id": "N001"},
            {"order_id": "O002", "execution_index": 0, "patient_id": "P001", "nurse_id": "N001"},
        ]
        graph = build_conflict_graph([], slots)
        assert len(graph["nodes"]) == 2
        assert graph["statistics"]["total_nodes"] == 2

    def test_build_graph_with_constraints(self):
        """Test building graph with constraint violations."""
        constraints = [
            {
                "type": "interval",
                "id": "C001",
                "description": "执行间隔不足",
                "involved_tasks": [
                    {"order_id": "O001", "execution_index": 0},
                    {"order_id": "O001", "execution_index": 1},
                ]
            }
        ]
        slots = [
            {"order_id": "O001", "execution_index": 0, "patient_id": "P001", "nurse_id": "N001"},
            {"order_id": "O001", "execution_index": 1, "patient_id": "P001", "nurse_id": "N001"},
        ]
        graph = build_conflict_graph(constraints, slots)
        assert len(graph["nodes"]) == 2
        assert len(graph["edges"]) == 1
        assert graph["statistics"]["conflicted_nodes"] == 2

    def test_build_graph_multiple_constraint_types(self):
        """Test building graph with multiple constraint types."""
        constraints = [
            {
                "type": "interval",
                "id": "C001",
                "description": "间隔冲突",
                "involved_tasks": [
                    {"order_id": "O001", "execution_index": 0},
                    {"order_id": "O001", "execution_index": 1},
                ]
            },
            {
                "type": "workload",
                "id": "C002",
                "description": "负载过高",
                "involved_tasks": [
                    {"order_id": "O002", "execution_index": 0},
                    {"order_id": "O003", "execution_index": 0},
                ]
            },
        ]
        slots = [
            {"order_id": "O001", "execution_index": 0},
            {"order_id": "O001", "execution_index": 1},
            {"order_id": "O002", "execution_index": 0},
            {"order_id": "O003", "execution_index": 0},
        ]
        graph = build_conflict_graph(constraints, slots)
        assert graph["statistics"]["total_edges"] == 2

    def test_render_empty_graph_html(self):
        """Test rendering empty graph to HTML."""
        graph = {"nodes": [], "edges": [], "statistics": {"total_nodes": 0, "total_edges": 0, "conflicted_nodes": 0}}
        html = render_conflict_graph_html(graph)
        assert "<html" in html
        assert "约束冲突分析图" in html
        assert "未检测到冲突" in html

    def test_render_graph_with_conflicts_html(self):
        """Test rendering graph with conflicts to HTML."""
        graph = {
            "nodes": [
                {
                    "id": "task_O001_0",
                    "type": "task",
                    "order_id": "O001",
                    "patient_id": "P001",
                    "nurse_id": "N001",
                    "execution_time": "10:00",
                    "shift_type": "day",
                    "conflicts": [
                        {"type": "interval", "description": "间隔不足"}
                    ]
                }
            ],
            "edges": [
                {"source": "task_O001_0", "target": "task_O001_1", "type": "interval", "description": "间隔冲突"}
            ],
            "statistics": {"total_nodes": 1, "total_edges": 1, "conflicted_nodes": 1}
        }
        html = render_conflict_graph_html(graph)
        assert "O001" in html
        assert "间隔冲突" in html
        assert "冲突详情" in html

    def test_render_graph_with_all_shift_types(self):
        """Test rendering graph with all shift types."""
        graph = {
            "nodes": [
                {"id": "task_1", "order_id": "O001", "shift_type": "day", "execution_time": "10:00", "conflicts": []},
                {"id": "task_2", "order_id": "O002", "shift_type": "evening", "execution_time": "18:00", "conflicts": []},
                {"id": "task_3", "order_id": "O003", "shift_type": "night", "execution_time": "02:00", "conflicts": []},
            ],
            "edges": [],
            "statistics": {"total_nodes": 3, "total_edges": 0, "conflicted_nodes": 0}
        }
        html = render_conflict_graph_html(graph)
        # Check that all three shift types appear (as order IDs)
        assert "O001" in html
        assert "O002" in html
        assert "O003" in html

    def test_generate_and_save(self, tmp_path):
        """Test generating and saving HTML to file."""
        graph = {
            "nodes": [
                {"id": "task_1", "order_id": "O001", "shift_type": "day", "execution_time": "10:00", "conflicts": []},
            ],
            "edges": [],
            "statistics": {"total_nodes": 1, "total_edges": 0, "conflicted_nodes": 0}
        }
        output_file = tmp_path / "conflict_graph.html"
        generate_and_save(graph, str(output_file))
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "O001" in content

    def test_node_conflicts_accumulation(self):
        """Test that multiple conflicts are accumulated on a single node."""
        constraints = [
            {
                "type": "interval",
                "id": "C001",
                "description": "间隔冲突",
                "involved_tasks": [{"order_id": "O001", "execution_index": 0}]
            },
            {
                "type": "workload",
                "id": "C002",
                "description": "负载冲突",
                "involved_tasks": [{"order_id": "O001", "execution_index": 0}]
            },
        ]
        slots = [{"order_id": "O001", "execution_index": 0}]
        graph = build_conflict_graph(constraints, slots)

        node = graph["nodes"][0]
        assert len(node["conflicts"]) == 2

    def test_statistics_calculation(self):
        """Test that statistics are calculated correctly."""
        constraints = [
            {
                "type": "interval",
                "id": "C001",
                "description": "冲突",
                "involved_tasks": [
                    {"order_id": "O001", "execution_index": 0},
                    {"order_id": "O002", "execution_index": 0},
                ]
            }
        ]
        slots = [
            {"order_id": "O001", "execution_index": 0},
            {"order_id": "O002", "execution_index": 0},
            {"order_id": "O003", "execution_index": 0},
        ]
        graph = build_conflict_graph(constraints, slots)

        stats = graph["statistics"]
        assert stats["total_nodes"] == 3
        assert stats["total_edges"] == 1
        assert stats["conflicted_nodes"] == 2