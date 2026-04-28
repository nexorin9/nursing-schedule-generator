"""护士工作负载热力图可视化."""

from typing import List, Dict, Any, Optional
from pathlib import Path


def generate_heatmap_data(schedule_data: Dict[str, Any]) -> Dict[str, Any]:
    """生成热力图数据.

    Args:
        schedule_data: 排班数据，包含以下字段：
            - slots: List[Dict] - 执行时间槽列表
            - nurses: List[Dict] - 护士列表
            - shifts: List[Dict] - 班次配置

    Returns:
        热力图数据字典，包含：
            - nurse_workload: Dict[nurse_id, Dict[shift_type, task_count]]
            - average_workload: float
            - max_workload: int
            - min_workload: int
            - station_stats: Dict[station_id, Dict]
    """
    slots = schedule_data.get("slots", [])
    nurses = schedule_data.get("nurses", [])
    shifts = schedule_data.get("shifts", [])

    # 构建班次类型映射 (时间 -> 班次类型)
    shift_mapping = _build_shift_mapping(shifts)

    # 统计每个护士在各班次的任务数
    nurse_workload: Dict[str, Dict[str, int]] = {}
    for nurse in nurses:
        nurse_id = nurse.get("id", "")
        nurse_workload[nurse_id] = {"day": 0, "evening": 0, "night": 0, "total": 0}

    # 统计
    for slot in slots:
        nurse_id = slot.get("nurse_id", "")
        exec_time = slot.get("execution_time", "00:00")

        if nurse_id not in nurse_workload:
            nurse_workload[nurse_id] = {"day": 0, "evening": 0, "night": 0, "total": 0}

        # 确定执行时间属于哪个班次
        shift_type = _get_shift_type(exec_time, shift_mapping)
        if shift_type:
            nurse_workload[nurse_id][shift_type] += 1
        nurse_workload[nurse_id]["total"] += 1

    # 计算统计值
    total_tasks = [w["total"] for w in nurse_workload.values() if w["total"] > 0]
    avg_workload = sum(total_tasks) / len(total_tasks) if total_tasks else 0
    max_workload = max(total_tasks) if total_tasks else 0
    min_workload = min(total_tasks) if total_tasks else 0

    # 按病区统计
    station_stats = _calculate_station_stats(nurses, nurse_workload)

    return {
        "nurse_workload": nurse_workload,
        "average_workload": round(avg_workload, 2),
        "max_workload": max_workload,
        "min_workload": min_workload,
        "station_stats": station_stats,
    }


def _build_shift_mapping(shifts: List[Dict]) -> Dict[int, str]:
    """构建时间到班次的映射表.

    Args:
        shifts: 班次配置列表

    Returns:
        Dict[时间(分钟), 班次类型]
    """
    mapping: Dict[int, str] = {}
    for shift in shifts:
        shift_type = shift.get("type", "")
        start_time = shift.get("start_time", "")
        end_time = shift.get("end_time", "")

        start_minutes = _time_to_minutes(start_time, is_start=True)
        end_minutes = _time_to_minutes(end_time, is_start=False)

        # 处理跨午夜的情况
        if end_minutes <= start_minutes:
            # 跨午夜的班次 (例如 08:00-16:00 不跨午夜，但 20:00-08:00 跨午夜)
            # 映射从 start 到午夜 (1440)
            for m in range(start_minutes, 24 * 60):
                mapping[m] = shift_type
            # 映射从 0 到 end
            for m in range(0, end_minutes):
                mapping[m] = shift_type
        else:
            for m in range(start_minutes, end_minutes):
                mapping[m] = shift_type

    return mapping


def _time_to_minutes(t: Any, is_start: bool = True) -> int:
    """将时间对象或字符串转换为分钟数.

    Args:
        t: 时间对象或字符串
        is_start: 如果为True，表示作为班次开始时间
                  如果为False，表示作为班次结束时间
    """
    if isinstance(t, str):
        parts = t.split(":")
        hours = int(parts[0])
        minutes = int(parts[1])
        # 处理 24:00 表示法
        if hours == 24:
            # 在中国医院排班中，"24:00" 表示当天的结束/第二天的开始 (00:00)
            hours = 0
        return hours * 60 + minutes
    elif hasattr(t, "hour"):
        return t.hour * 60 + t.minute
    return 0


def _get_shift_type(exec_time: str, shift_mapping: Dict[int, str]) -> Optional[str]:
    """根据执行时间确定班次类型."""
    minutes = _time_to_minutes(exec_time)
    return shift_mapping.get(minutes)


def _calculate_station_stats(
    nurses: List[Dict],
    nurse_workload: Dict[str, Dict[str, int]]
) -> Dict[str, Dict[str, Any]]:
    """计算每个病区的统计数据."""
    station_data: Dict[str, Dict[str, Any]] = {}

    for nurse in nurses:
        nurse_id = nurse.get("id", "")
        station_id = nurse.get("station_id", "default")
        station_name = nurse.get("station_name", "默认病区")

        if station_id not in station_data:
            station_data[station_id] = {
                "station_name": station_name,
                "nurses": [],
                "total_tasks": 0,
                "nurse_count": 0,
            }

        workload = nurse_workload.get(nurse_id, {"total": 0})
        station_data[station_id]["nurses"].append({
            "nurse_id": nurse_id,
            "nurse_name": nurse.get("name", nurse_id),
            "task_count": workload.get("total", 0),
        })
        station_data[station_id]["total_tasks"] += workload.get("total", 0)
        station_data[station_id]["nurse_count"] += 1

    # 计算平均值
    for station_id, stats in station_data.items():
        nurse_count = stats["nurse_count"]
        if nurse_count > 0:
            stats["average_tasks"] = round(stats["total_tasks"] / nurse_count, 2)
        else:
            stats["average_tasks"] = 0

    return station_data


def render_heatmap_html(heatmap_data: Dict[str, Any]) -> str:
    """生成热力图 HTML.

    Args:
        heatmap_data: generate_heatmap_data() 返回的数据

    Returns:
        HTML 字符串
    """
    nurse_workload = heatmap_data.get("nurse_workload", {})
    average = heatmap_data.get("average_workload", 0)
    max_workload = heatmap_data.get("max_workload", 0)
    min_workload = heatmap_data.get("min_workload", 0)
    station_stats = heatmap_data.get("station_stats", {})

    # 计算颜色
    max_color_value = max(max_workload, 1)

    # 按总任务数排序护士
    sorted_nurses = sorted(
        nurse_workload.items(),
        key=lambda x: x[1].get("total", 0),
        reverse=True
    )

    rows_html = []
    for nurse_id, workload in sorted_nurses:
        total = workload.get("total", 0)
        day = workload.get("day", 0)
        evening = workload.get("evening", 0)
        night = workload.get("night", 0)

        # 计算颜色强度 (基于总数)
        intensity = min(total / max_color_value, 1.0) if max_color_value > 0 else 0
        color = _get_heat_color(intensity)

        # 计算与平均值的偏差
        deviation = total - average
        deviation_text = f"+{deviation:.1f}" if deviation > 0 else f"{deviation:.1f}"
        deviation_class = "positive" if deviation > 0 else "negative" if deviation < 0 else "neutral"

        rows_html.append(f"""
            <tr class="nurse-row">
                <td class="nurse-name">{nurse_id}</td>
                <td class="shift-cell" data-value="{day}">
                    <span class="cell-content" style="background: {_get_shift_color('day', day, max_workload)}">{day}</span>
                </td>
                <td class="shift-cell" data-value="{evening}">
                    <span class="cell-content" style="background: {_get_shift_color('evening', evening, max_workload)}">{evening}</span>
                </td>
                <td class="shift-cell" data-value="{night}">
                    <span class="cell-content" style="background: {_get_shift_color('night', night, max_workload)}">{night}</span>
                </td>
                <td class="total-cell" style="background: {color}">{total}</td>
                <td class="deviation-cell {deviation_class}">{deviation_text}</td>
            </tr>
        """)

    # 病区统计
    station_rows_html = []
    for station_id, stats in sorted(station_stats.items(), key=lambda x: x[1].get("total_tasks", 0), reverse=True):
        station_rows_html.append(f"""
            <tr>
                <td>{stats.get('station_name', station_id)}</td>
                <td>{stats.get('nurse_count', 0)}</td>
                <td>{stats.get('total_tasks', 0)}</td>
                <td>{stats.get('average_tasks', 0)}</td>
            </tr>
        """)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>护士工作负载热力图</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: #f5f5f5;
            padding: 20px;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #1976D2, #2196F3);
            color: white;
            padding: 20px 30px;
        }}
        .header h1 {{ font-size: 24px; font-weight: 500; }}
        .stats-bar {{
            display: flex;
            gap: 30px;
            padding: 15px 30px;
            background: #fafafa;
            border-bottom: 1px solid #eee;
        }}
        .stat-item {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .stat-label {{ font-size: 13px; color: #666; }}
        .stat-value {{ font-size: 16px; font-weight: 600; color: #333; }}
        .stat-value.high {{ color: #e53935; }}
        .stat-value.low {{ color: #43a047; }}
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        th, td {{
            padding: 12px 15px;
            text-align: center;
            border-bottom: 1px solid #eee;
        }}
        th {{
            background: #fafafa;
            font-weight: 500;
            color: #333;
            font-size: 13px;
        }}
        .nurse-name {{
            text-align: left !important;
            font-weight: 500;
        }}
        .shift-cell .cell-content {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 4px;
            color: white;
            font-weight: 500;
        }}
        .total-cell {{
            color: white;
            font-weight: 600;
        }}
        .deviation-cell {{
            font-weight: 500;
        }}
        .deviation-cell.positive {{ color: #e53935; }}
        .deviation-cell.negative {{ color: #43a047; }}
        .deviation-cell.neutral {{ color: #999; }}
        .section {{ padding: 20px 30px; }}
        .section-title {{
            font-size: 16px;
            font-weight: 500;
            margin-bottom: 15px;
            color: #333;
        }}
        .legend {{
            display: flex;
            align-items: center;
            gap: 20px;
            padding: 15px 30px;
            background: #fafafa;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 13px;
        }}
        .legend-color {{
            width: 20px;
            height: 20px;
            border-radius: 3px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>护士工作负载热力图</h1>
        </div>
        <div class="stats-bar">
            <div class="stat-item">
                <span class="stat-label">平均任务数:</span>
                <span class="stat-value">{average:.1f}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">最高:</span>
                <span class="stat-value high">{max_workload}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">最低:</span>
                <span class="stat-value low">{min_workload}</span>
            </div>
        </div>
        <table>
            <thead>
                <tr>
                    <th>护士</th>
                    <th>白班</th>
                    <th>小夜班</th>
                    <th>大夜班</th>
                    <th>总计</th>
                    <th>偏差</th>
                </tr>
            </thead>
            <tbody>
                {"".join(rows_html)}
            </tbody>
        </table>
        <div class="section">
            <h3 class="section-title">病区统计</h3>
            <table>
                <thead>
                    <tr>
                        <th>病区</th>
                        <th>护士数</th>
                        <th>总任务数</th>
                        <th>人均任务</th>
                    </tr>
                </thead>
                <tbody>
                    {"".join(station_rows_html)}
                </tbody>
            </table>
        </div>
        <div class="legend">
            <span class="legend-item">
                <div class="legend-color" style="background: #ffebee;"></div>
                <span>低负载</span>
            </span>
            <span class="legend-item">
                <div class="legend-color" style="background: #ffcdd2;"></div>
                <span></span>
            </span>
            <span class="legend-item">
                <div class="legend-color" style="background: #ef9a9a;"></div>
                <span></span>
            </span>
            <span class="legend-item">
                <div class="legend-color" style="background: #e57373;"></div>
                <span></span>
            </span>
            <span class="legend-item">
                <div class="legend-color" style="background: #ef5350;"></div>
                <span>高负载</span>
            </span>
        </div>
    </div>
</body>
</html>"""
    return html


def _get_heat_color(intensity: float) -> str:
    """根据强度获取热力图颜色."""
    if intensity < 0.2:
        return "#ffebee"
    elif intensity < 0.4:
        return "#ffcdd2"
    elif intensity < 0.6:
        return "#ef9a9a"
    elif intensity < 0.8:
        return "#e57373"
    else:
        return "#ef5350"


def _get_shift_color(shift_type: str, value: int, max_value: int) -> str:
    """根据班次和值获取颜色."""
    if max_value == 0:
        return "#e0e0e0"

    intensity = value / max_value
    if shift_type == "day":
        # 白班：绿色系
        if intensity < 0.2:
            return "#e8f5e9"
        elif intensity < 0.4:
            return "#c8e6c9"
        elif intensity < 0.6:
            return "#a5d6a7"
        elif intensity < 0.8:
            return "#66bb6a"
        else:
            return "#43a047"
    elif shift_type == "evening":
        # 小夜班：橙色系
        if intensity < 0.2:
            return "#fff3e0"
        elif intensity < 0.4:
            return "#ffe0b2"
        elif intensity < 0.6:
            return "#ffcc80"
        elif intensity < 0.8:
            return "#ffb74d"
        else:
            return "#ff9800"
    else:
        # 夜班：蓝色系 - 0.8 以下用浅蓝，0.8及以上用深蓝
        if intensity <= 0.2:
            return "#e3f2fd"
        elif intensity <= 0.4:
            return "#bbdefb"
        elif intensity <= 0.6:
            return "#90caf9"
        elif intensity <= 0.8:
            return "#64b5f6"
        else:
            return "#2196f3"


def generate_and_save(schedule_data: Dict[str, Any], output_path: str) -> str:
    """生成热力图并保存到文件.

    Args:
        schedule_data: 排班数据
        output_path: 输出文件路径

    Returns:
        生成的 HTML 字符串
    """
    heatmap_data = generate_heatmap_data(schedule_data)
    html = render_heatmap_html(heatmap_data)
    Path(output_path).write_text(html, encoding="utf-8")
    return html