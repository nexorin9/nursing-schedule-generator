"""Constraint conflict graph visualization - generate HTML visualization of constraint conflicts."""

import json
from typing import Dict, List, Any, Optional
from pathlib import Path


def build_conflict_graph(constraints: List[Dict[str, Any]], execution_slots: List[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Build conflict graph from constraints and execution slots.

    Args:
        constraints: List of constraint violation dictionaries
        execution_slots: Optional list of execution slot dictionaries

    Returns:
        Dictionary containing nodes (orders/tasks) and edges (conflicts)
    """
    nodes = []
    edges = []
    node_index = {}

    # 添加节点 - 每个执行时间点作为一个节点
    if execution_slots:
        for slot in execution_slots:
            node_id = f"task_{slot.get('order_id', 'unknown')}_{slot.get('execution_index', 0)}"
            if node_id not in node_index:
                node_index[node_id] = len(nodes)
                nodes.append({
                    "id": node_id,
                    "type": "task",
                    "order_id": slot.get("order_id", ""),
                    "patient_id": slot.get("patient_id", ""),
                    "nurse_id": slot.get("nurse_id", ""),
                    "execution_time": slot.get("execution_time", ""),
                    "shift_type": slot.get("shift_type", ""),
                    "conflicts": [],
                })

    # 添加约束冲突边
    for constraint in constraints:
        conflict_type = constraint.get("type", "unknown")
        involved_tasks = constraint.get("involved_tasks", [])

        for task in involved_tasks:
            task_id = f"task_{task.get('order_id', 'unknown')}_{task.get('execution_index', 0)}"
            if task_id in node_index:
                nodes[node_index[task_id]]["conflicts"].append({
                    "type": conflict_type,
                    "constraint_id": constraint.get("id", ""),
                    "description": constraint.get("description", ""),
                })

        # 为冲突的任务之间添加边
        for i in range(len(involved_tasks)):
            for j in range(i + 1, len(involved_tasks)):
                task_i = involved_tasks[i]
                task_j = involved_tasks[j]
                node_i_id = f"task_{task_i.get('order_id', 'unknown')}_{task_i.get('execution_index', 0)}"
                node_j_id = f"task_{task_j.get('order_id', 'unknown')}_{task_j.get('execution_index', 0)}"

                if node_i_id in node_index and node_j_id in node_index:
                    edges.append({
                        "source": node_i_id,
                        "target": node_j_id,
                        "type": conflict_type,
                        "description": constraint.get("description", ""),
                    })

    return {
        "nodes": nodes,
        "edges": edges,
        "statistics": {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "conflicted_nodes": sum(1 for n in nodes if n["conflicts"]),
        }
    }


def render_conflict_graph_html(graph: Dict[str, Any]) -> str:
    """Render conflict graph as HTML string.

    Args:
        graph: Conflict graph dictionary from build_conflict_graph()

    Returns:
        HTML string representing the conflict graph visualization
    """
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    stats = graph.get("statistics", {})

    # 生成节点和边的JSON
    nodes_json = json.dumps(nodes, ensure_ascii=False)
    edges_json = json.dumps(edges, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>约束冲突图</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #1a1a2e;
            color: #eee;
            min-height: 100vh;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px 30px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.3);
        }}
        .header h1 {{
            font-size: 1.5rem;
            margin-bottom: 5px;
        }}
        .stats {{
            display: flex;
            gap: 20px;
            font-size: 0.9rem;
            opacity: 0.9;
        }}
        .stats span {{
            background: rgba(255,255,255,0.2);
            padding: 3px 10px;
            border-radius: 12px;
        }}
        .container {{
            padding: 20px;
        }}
        .info-panel {{
            background: #16213e;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
        }}
        .info-panel h2 {{
            font-size: 1.1rem;
            margin-bottom: 15px;
            color: #667eea;
        }}
        .legend {{
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .legend-color {{
            width: 16px;
            height: 16px;
            border-radius: 4px;
        }}
        .legend-color.interval {{ background: #e74c3c; }}
        .legend-color.workload {{ background: #f39c12; }}
        .legend-color.mutual {{ background: #9b59b6; }}
        .legend-color.boundary {{ background: #3498db; }}
        .legend-color.normal {{ background: #2ecc71; }}
        .graph-container {{
            background: #16213e;
            border-radius: 10px;
            padding: 20px;
            min-height: 400px;
        }}
        .node {{
            position: absolute;
            padding: 8px 12px;
            border-radius: 8px;
            font-size: 0.75rem;
            cursor: pointer;
            transition: transform 0.2s, box-shadow 0.2s;
        }}
        .node:hover {{
            transform: scale(1.05);
            box-shadow: 0 4px 15px rgba(0,0,0,0.4);
        }}
        .node.task {{ background: #2ecc71; color: #fff; }}
        .node.conflict {{ background: #e74c3c; color: #fff; }}
        .edge {{
            position: absolute;
            height: 2px;
            transform-origin: left center;
            pointer-events: none;
        }}
        .edge.interval {{ background: #e74c3c; }}
        .edge.workload {{ background: #f39c12; }}
        .edge.mutual {{ background: #9b59b6; }}
        .edge.boundary {{ background: #3498db; }}
        .timeline {{
            background: #0f3460;
            border-radius: 8px;
            padding: 15px;
            margin-top: 20px;
        }}
        .timeline-header {{
            font-size: 0.9rem;
            margin-bottom: 10px;
            color: #667eea;
        }}
        .timeline-grid {{
            display: flex;
            gap: 2px;
            height: 30px;
            align-items: center;
        }}
        .time-slot {{
            flex: 1;
            background: rgba(255,255,255,0.1);
            height: 100%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 0.6rem;
            border-radius: 2px;
        }}
        .conflict-list {{
            margin-top: 20px;
        }}
        .conflict-item {{
            background: rgba(231, 76, 60, 0.2);
            border-left: 3px solid #e74c3c;
            padding: 10px 15px;
            margin-bottom: 8px;
            border-radius: 0 8px 8px 0;
        }}
        .conflict-item h4 {{
            font-size: 0.9rem;
            margin-bottom: 5px;
        }}
        .conflict-item p {{
            font-size: 0.75rem;
            opacity: 0.8;
        }}
        .no-conflicts {{
            text-align: center;
            padding: 40px;
            color: #2ecc71;
            font-size: 1.1rem;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>约束冲突分析图</h1>
        <div class="stats">
            <span>节点数: {stats.get('total_nodes', 0)}</span>
            <span>冲突边数: {stats.get('total_edges', 0)}</span>
            <span>冲突节点: {stats.get('conflicted_nodes', 0)}</span>
        </div>
    </div>
    <div class="container">
        <div class="info-panel">
            <h2>图例</h2>
            <div class="legend">
                <div class="legend-item">
                    <div class="legend-color interval"></div>
                    <span>间隔冲突</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color workload"></div>
                    <span>负载冲突</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color mutual"></div>
                    <span>互斥冲突</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color boundary"></div>
                    <span>边界冲突</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color normal"></div>
                    <span>正常节点</span>
                </div>
            </div>
        </div>
        <div class="graph-container" id="graph">
"""

    # 添加冲突节点
    for node in nodes:
        has_conflict = len(node.get("conflicts", [])) > 0
        node_class = "conflict" if has_conflict else "task"

        # 根据班次分配大致位置
        shift_type = node.get("shift_type", "day")
        shift_offset = {"day": 0, "evening": 33, "night": 66}.get(shift_type, 0)
        day_index = node.get("execution_index", 0) % 3  # 简化处理
        left = shift_offset + (day_index * 10)
        top = 50 + (hash(node["id"]) % 300)

        conflicts_json = json.dumps(node.get("conflicts", []), ensure_ascii=False)

        html += f'''
            <div class="node {node_class}" style="left: {left}%; top: {top}px;"
                 data-info='{conflicts_json}'>
                {node.get('order_id', 'N/A')}<br/>
                <small>{node.get('execution_time', '')}</small>
            </div>
'''

    # 添加边（简化显示）
    for i, edge in enumerate(edges[:20]):  # 限制显示前20条边
        source_pos = (hash(edge["source"]) % 80) + 10
        target_pos = (hash(edge["target"]) % 80) + 10
        edge_type = edge.get("type", "interval")

        html += f'''
            <div class="edge {edge_type}" style="
                left: {min(source_pos, target_pos)}%;
                top: {100 + i * 15}px;
                width: {abs(target_pos - source_pos)}%;
            "></div>
'''

    # 冲突详情列表
    conflicted_nodes = [n for n in nodes if n.get("conflicts")]
    if conflicted_nodes:
        html += '''
        <div class="conflict-list">
            <h3 style="color: #e74c3c; margin-bottom: 15px;">冲突详情</h3>
'''
        for node in conflicted_nodes[:10]:
            html += f'''
            <div class="conflict-item">
                <h4>任务: {node.get("order_id", "N/A")}</h4>
                <p>护士: {node.get("nurse_id", "N/A")} | 时间: {node.get("execution_time", "N/A")}</p>
'''
            for conflict in node.get("conflicts", []):
                html += f'''<p>• {conflict.get("type", "unknown")}: {conflict.get("description", "")}</p>'''
            html += '</div>'

        html += '</div>'
    else:
        html += '<div class="no-conflicts">✓ 未检测到冲突，排班结果符合约束</div>'

    html += '''
        </div>
    </div>
    <script>
        // 添加交互效果
        document.querySelectorAll('.node').forEach(node => {
            node.addEventListener('click', () => {
                const info = node.getAttribute('data-info');
                alert('冲突信息: ' + info);
            });
        });
    </script>
</body>
</html>'''

    return html


def generate_and_save(graph: Dict[str, Any], output_path: str):
    """Generate and save conflict graph HTML to file.

    Args:
        graph: Conflict graph dictionary
        output_path: Output file path
    """
    html = render_conflict_graph_html(graph)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)