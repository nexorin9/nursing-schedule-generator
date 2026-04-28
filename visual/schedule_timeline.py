"""护理执行时间表 HTML 时间轴可视化."""

from datetime import time, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path


# 班次颜色配置
SHIFT_COLORS = {
    "day": "#4CAF50",      # 绿色 - 白班
    "evening": "#FF9800",   # 橙色 - 小夜班
    "night": "#3F51B5",    # 蓝色 - 大夜班
}

# 医嘱类型颜色
ORDER_TYPE_COLORS = {
    "Q4H": "#E91E63",   # 粉红
    "Q6H": "#9C27B0",   # 紫色
    "Q8H": "#673AB7",   # 深紫
    "Q12H": "#3F51B5",  # 蓝色
    "BID": "#2196F3",   # 浅蓝
    "TID": "#00BCD4",   # 青色
    "QD": "#009688",     # 蓝绿
}

# 默认颜色
DEFAULT_COLOR = "#607D8B"


def time_to_minutes(t: Any) -> int:
    """将时间对象或字符串转换为分钟数（从0点开始）."""
    if isinstance(t, str):
        parts = t.split(":")
        return int(parts[0]) * 60 + int(parts[1])
    elif hasattr(t, "hour"):
        return t.hour * 60 + t.minute
    return 0


def generate_timeline_html(
    schedule_data: Dict[str, Any],
    output_path: Optional[str] = None,
    title: str = "护理执行时间表"
) -> str:
    """生成排班时间轴 HTML 页面.

    Args:
        schedule_data: 排班数据，包含以下字段：
            - slots: List[Dict] - 执行时间槽列表
            - nurses: List[Dict] - 护士列表
            - orders: List[Dict] - 医嘱列表
            - patients: List[Dict] - 患者列表
            - shifts: List[Dict] - 班次配置
        output_path: 输出文件路径（可选）
        title: 页面标题

    Returns:
        HTML 字符串
    """
    slots = schedule_data.get("slots", [])
    nurses = schedule_data.get("nurses", [])
    orders = schedule_data.get("orders", [])
    shifts = schedule_data.get("shifts", [])

    # 按护士分组
    nurse_ids = sorted(set(slot.get("nurse_id") for slot in slots))

    # 获取班次信息
    shift_schedule = _build_shift_schedule(shifts)

    # 生成 HTML
    html_parts = [
        _generate_html_header(title),
        _generate_filter_section(),
        _generate_legend_section(orders),
        _generate_timeline_container_start(),
        _generate_shift_background(shifts),
    ]

    # 生成护士行
    for nurse_id in nurse_ids:
        nurse_slots = [s for s in slots if s.get("nurse_id") == nurse_id]
        nurse_info = _get_nurse_info(nurse_id, nurses)
        html_parts.append(_render_nurse_row(nurse_id, nurse_info, nurse_slots, orders, shift_schedule))

    html_parts.extend([
        _generate_timeline_container_end(),
        _generate_time_axis(shifts),
        _generate_footer_script(),
    ])

    html = "\n".join(html_parts)

    if output_path:
        Path(output_path).write_text(html, encoding="utf-8")

    return html


def _generate_html_header(title: str) -> str:
    """生成 HTML 头部."""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: #f5f5f5;
            padding: 20px;
        }}
        .container {{
            max-width: 1400px;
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
        .header h1 {{
            font-size: 24px;
            font-weight: 500;
        }}
        .filters {{
            background: #fafafa;
            padding: 15px 30px;
            border-bottom: 1px solid #eee;
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
            align-items: center;
        }}
        .filter-group {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .filter-group label {{
            font-size: 14px;
            color: #666;
        }}
        .filter-group select, .filter-group input {{
            padding: 6px 12px;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 14px;
        }}
        .legend {{
            padding: 15px 30px;
            border-bottom: 1px solid #eee;
            display: flex;
            flex-wrap: wrap;
            gap: 20px;
        }}
        .legend-section {{
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .legend-section-title {{
            font-size: 12px;
            color: #999;
            text-transform: uppercase;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 5px;
            font-size: 13px;
        }}
        .legend-color {{
            width: 16px;
            height: 16px;
            border-radius: 3px;
        }}
        .timeline-container {{
            overflow-x: auto;
            padding: 20px 30px;
        }}
        .timeline {{
            position: relative;
            min-width: 1200px;
        }}
        .time-axis {{
            display: flex;
            border-bottom: 2px solid #333;
            margin-left: 150px;
            position: sticky;
            top: 0;
            background: white;
            z-index: 10;
        }}
        .time-slot {{
            flex: 1;
            text-align: center;
            font-size: 11px;
            color: #666;
            padding: 8px 0;
            border-left: 1px solid #eee;
            min-width: 50px;
        }}
        .nurse-row {{
            display: flex;
            align-items: center;
            border-bottom: 1px solid #eee;
            min-height: 50px;
        }}
        .nurse-info {{
            width: 150px;
            padding: 10px 15px;
            font-size: 13px;
            color: #333;
            flex-shrink: 0;
            border-right: 1px solid #eee;
            background: #fafafa;
        }}
        .nurse-name {{
            font-weight: 500;
            margin-bottom: 2px;
        }}
        .nurse-station {{
            font-size: 11px;
            color: #999;
        }}
        .nurse-timeline {{
            flex: 1;
            position: relative;
            height: 50px;
            display: flex;
        }}
        .shift-block {{
            position: absolute;
            top: 0;
            height: 100%;
            opacity: 0.1;
        }}
        .task-block {{
            position: absolute;
            top: 8px;
            height: 34px;
            border-radius: 4px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 11px;
            color: white;
            cursor: pointer;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            padding: 0 4px;
            transition: transform 0.2s, box-shadow 0.2s;
        }}
        .task-block:hover {{
            transform: scale(1.05);
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            z-index: 100;
        }}
        .task-tooltip {{
            display: none;
            position: fixed;
            background: rgba(0,0,0,0.85);
            color: white;
            padding: 10px 15px;
            border-radius: 6px;
            font-size: 12px;
            z-index: 1000;
            max-width: 250px;
            line-height: 1.5;
        }}
        .export-btn {{
            background: #4CAF50;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 14px;
        }}
        .export-btn:hover {{
            background: #45a049;
        }}
    </style>
</head>
<body>"""


def _generate_filter_section() -> str:
    """生成筛选区域."""
    return """
    <div class="filters">
        <div class="filter-group">
            <label>护士:</label>
            <select id="nurse-filter">
                <option value="">全部护士</option>
            </select>
        </div>
        <div class="filter-group">
            <label>班次:</label>
            <select id="shift-filter">
                <option value="">全部班次</option>
                <option value="day">白班</option>
                <option value="evening">小夜班</option>
                <option value="night">大夜班</option>
            </select>
        </div>
        <div class="filter-group">
            <label>日期:</label>
            <input type="date" id="date-filter">
        </div>
        <button class="export-btn" onclick="exportToPNG()">导出 PNG</button>
    </div>"""


def _generate_legend_section(orders: List[Dict]) -> str:
    """生成图例区域."""
    # 收集所有医嘱类型
    order_types = set()
    for order in orders:
        interval = order.get("interval_hours", 0)
        if interval == 4:
            order_types.add("Q4H")
        elif interval == 6:
            order_types.add("Q6H")
        elif interval == 8:
            order_types.add("Q8H")
        elif interval == 12:
            order_types.add("Q12H")
        elif interval == 2:
            order_types.add("BID")
        elif interval == 3:
            order_types.add("TID")
        elif interval == 1:
            order_types.add("QD")

    # 班次图例
    shift_legend = """
        <div class="legend-section">
            <span class="legend-section-title">班次</span>
    """
    for shift_type, color in SHIFT_COLORS.items():
        shift_name = {"day": "白班", "evening": "小夜班", "night": "大夜班"}.get(shift_type, shift_type)
        shift_legend += f"""
            <div class="legend-item">
                <div class="legend-color" style="background: {color}"></div>
                <span>{shift_name}</span>
            </div>
    """
    shift_legend += "</div>"

    # 医嘱类型图例
    order_legend = """
        <div class="legend-section">
            <span class="legend-section-title">医嘱类型</span>
    """
    for order_type in sorted(order_types):
        color = ORDER_TYPE_COLORS.get(order_type, DEFAULT_COLOR)
        order_legend += f"""
            <div class="legend-item">
                <div class="legend-color" style="background: {color}"></div>
                <span>{order_type}</span>
            </div>
    """
    order_legend += "</div>"

    return f"""
    <div class="legend">
        {shift_legend}
        {order_legend}
    </div>"""


def _generate_timeline_container_start() -> str:
    """生成时间轴容器开始."""
    return """
    <div class="timeline-container">
        <div class="timeline" id="timeline">"""


def _generate_timeline_container_end() -> str:
    """生成时间轴容器结束."""
    return """        </div>
    </div>"""


def _generate_shift_background(shifts: List[Dict]) -> str:
    """生成班次背景."""
    if not shifts:
        return ""

    # 计算总时间范围（假设 24 小时）
    blocks_html = """
        <div class="shift-backgrounds" style="position: absolute; top: 0; left: 150px; right: 0; height: 100%; display: flex;">
    """
    for shift in shifts:
        shift_type = shift.get("type", "")
        color = SHIFT_COLORS.get(shift_type, "#ccc")
        blocks_html += f"""
            <div class="shift-block" style="background: {color}; flex: 1;"></div>
    """
    blocks_html += "</div>"

    return blocks_html


def _render_nurse_row(
    nurse_id: str,
    nurse_info: Dict,
    slots: List[Dict],
    orders: List[Dict],
    shift_schedule: Dict
) -> str:
    """渲染单个护士的时间轴行.

    Args:
        nurse_id: 护士ID
        nurse_info: 护士信息字典
        slots: 该护士的执行时间槽
        orders: 医嘱列表
        shift_schedule: 班次配置

    Returns:
        HTML 字符串
    """
    nurse_name = nurse_info.get("name", nurse_id)
    station_name = nurse_info.get("station_name", "")

    # 获取该护士的颜色偏好
    nurse_color = nurse_info.get("color", "#607D8B")

    # 生成任务块
    task_blocks = []
    for slot in slots:
        order_id = slot.get("order_id", "")
        order = _get_order_by_id(order_id, orders)
        exec_time = slot.get("execution_time", "00:00")
        duration = slot.get("duration_minutes", 15)

        # 获取医嘱类型颜色
        if order:
            interval = order.get("interval_hours", 0)
            if interval == 4:
                color = ORDER_TYPE_COLORS.get("Q4H", DEFAULT_COLOR)
            elif interval == 6:
                color = ORDER_TYPE_COLORS.get("Q6H", DEFAULT_COLOR)
            elif interval == 8:
                color = ORDER_TYPE_COLORS.get("Q8H", DEFAULT_COLOR)
            elif interval == 12:
                color = ORDER_TYPE_COLORS.get("Q12H", DEFAULT_COLOR)
            elif interval == 2:
                color = ORDER_TYPE_COLORS.get("BID", DEFAULT_COLOR)
            elif interval == 3:
                color = ORDER_TYPE_COLORS.get("TID", DEFAULT_COLOR)
            elif interval == 1:
                color = ORDER_TYPE_COLORS.get("QD", DEFAULT_COLOR)
            else:
                color = DEFAULT_COLOR
            drug_name = order.get("drug_name", order_id)
            patient_name = order.get("patient_name", "")
        else:
            color = DEFAULT_COLOR
            drug_name = order_id
            patient_name = ""

        # 计算位置和宽度
        minutes = time_to_minutes(exec_time)
        left_percent = (minutes / (24 * 60)) * 100
        width_percent = (duration / (24 * 60)) * 100

        # 工具提示内容
        tooltip = f"""
            <b>患者:</b> {patient_name}<br>
            <b>药品:</b> {drug_name}<br>
            <b>执行时间:</b> {exec_time}<br>
            <b>时长:</b> {duration}分钟
        """

        task_blocks.append(f"""
            <div class="task-block"
                 style="left: {left_percent}%; width: {max(width_percent, 0.5)}%; background: {color};"
                 data-tooltip='{tooltip}'
                 onclick="showTooltip(event, this)">
                {drug_name[:8] if len(drug_name) > 8 else drug_name}
            </div>
        """)

    return f"""
        <div class="nurse-row" data-nurse="{nurse_id}">
            <div class="nurse-info">
                <div class="nurse-name">{nurse_name}</div>
                <div class="nurse-station">{station_name}</div>
            </div>
            <div class="nurse-timeline">
                {"".join(task_blocks)}
            </div>
        </div>"""


def _generate_time_axis(shifts: List[Dict]) -> str:
    """生成时间轴刻度."""
    hours = []
    for h in range(24):
        hours.append(f"""
            <div class="time-slot">{h:02d}:00</div>
        """)

    return f"""
        <div class="time-axis">
            {"".join(hours)}
        </div>
    """


def _generate_footer_script() -> str:
    """生成页脚和脚本."""
    return """
    <div class="task-tooltip" id="tooltip"></div>

    <script>
        // 工具提示
        function showTooltip(event, element) {
            const tooltip = document.getElementById('tooltip');
            const html = element.getAttribute('data-tooltip');
            tooltip.innerHTML = html;
            tooltip.style.display = 'block';
            tooltip.style.left = (event.clientX + 10) + 'px';
            tooltip.style.top = (event.clientY + 10) + 'px';
        }

        document.addEventListener('click', function(event) {
            const tooltip = document.getElementById('tooltip');
            if (!event.target.classList.contains('task-block')) {
                tooltip.style.display = 'none';
            }
        });

        // 筛选功能
        document.getElementById('nurse-filter').addEventListener('change', filterTimeline);
        document.getElementById('shift-filter').addEventListener('change', filterTimeline);

        function filterTimeline() {
            const nurseFilter = document.getElementById('nurse-filter').value;
            const rows = document.querySelectorAll('.nurse-row');

            rows.forEach(row => {
                const nurseId = row.getAttribute('data-nurse');
                if (!nurseFilter || nurseId === nurseFilter) {
                    row.style.display = 'flex';
                } else {
                    row.style.display = 'none';
                }
            });
        }

        // 导出 PNG 功能（使用 html2canvas）
        function exportToPNG() {
            const timeline = document.getElementById('timeline');
            html2canvas(timeline).then(canvas => {
                const link = document.createElement('a');
                link.download = 'schedule-timeline.png';
                link.href = canvas.toDataURL('image/png');
                link.click();
            });
        }
    </script>

    <script src="https://html2canvas.hertzen.com/dist/html2canvas.min.js"></script>
</body>
</html>"""


def _build_shift_schedule(shifts: List[Dict]) -> Dict:
    """构建班次查询表."""
    schedule = {}
    for shift in shifts:
        shift_type = shift.get("type", "")
        schedule[shift_type] = shift
    return schedule


def _get_nurse_info(nurse_id: str, nurses: List[Dict]) -> Dict:
    """获取护士信息."""
    for nurse in nurses:
        if nurse.get("id") == nurse_id:
            return nurse
    return {"name": nurse_id, "station_name": ""}


def _get_order_by_id(order_id: str, orders: List[Dict]) -> Optional[Dict]:
    """根据ID获取医嘱."""
    for order in orders:
        if order.get("id") == order_id:
            return order
    return None


def render_nurse_rows(
    nurses: List[Dict],
    schedule: Dict[str, Any]
) -> str:
    """渲染多行护士时间轴（供外部调用）.

    Args:
        nurses: 护士列表
        schedule: 排班数据

    Returns:
        HTML 字符串
    """
    slots = schedule.get("slots", [])
    orders = schedule.get("orders", [])
    shifts = schedule.get("shifts", [])
    shift_schedule = _build_shift_schedule(shifts)

    rows = []
    for nurse in nurses:
        nurse_id = nurse.get("id", "")
        nurse_slots = [s for s in slots if s.get("nurse_id") == nurse_id]
        rows.append(_render_nurse_row(nurse_id, nurse, nurse_slots, orders, shift_schedule))

    return "\n".join(rows)


def add_legend_and_filters(html: str, orders: List[Dict] = None) -> str:
    """为已有 HTML 添加图例和筛选器（扩展用）.

    Args:
        html: 原始 HTML
        orders: 医嘱列表

    Returns:
        修改后的 HTML
    """
    # 如果没有医嘱数据，直接返回
    if not orders:
        return html

    # 添加医嘱类型图例
    legend_section = _generate_legend_section(orders)

    # 在 timeline-container 前插入 legend
    return html.replace(
        '<div class="timeline-container">',
        legend_section + '\n    <div class="timeline-container">'
    )
