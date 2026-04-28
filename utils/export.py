"""Data export utilities - export schedule to multiple formats (JSON, CSV, Excel, PDF)."""

import json
import csv
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime


def export_json(schedule: Dict[str, Any], path: str) -> None:
    """Export schedule to JSON format.

    Args:
        schedule: Schedule dictionary containing execution slots and metadata
        path: Output file path
    """
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(schedule, f, ensure_ascii=False, indent=2)


def export_csv(schedule: Dict[str, Any], path: str, include_header: bool = True) -> None:
    """Export schedule to CSV format with UTF-8 BOM encoding for Excel compatibility.

    Args:
        schedule: Schedule dictionary containing execution slots
        path: Output file path
        include_header: Whether to include CSV header row
    """
    Path(path).parent.mkdir(parents=True, exist_ok=True)

    execution_slots = schedule.get("execution_slots", [])

    # UTF-8 BOM for Excel compatibility
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)

        if include_header:
            writer.writerow([
                "日期",
                "班次",
                "护士ID",
                "护士姓名",
                "患者ID",
                "患者姓名",
                "医嘱ID",
                "医嘱名称",
                "执行时间",
                "持续时长(分钟)",
                "状态"
            ])

        for slot in execution_slots:
            writer.writerow([
                slot.get("day", ""),
                slot.get("shift_type", ""),
                slot.get("nurse_id", ""),
                slot.get("nurse_name", ""),
                slot.get("patient_id", ""),
                slot.get("patient_name", ""),
                slot.get("order_id", ""),
                slot.get("order_name", ""),
                slot.get("execution_time", ""),
                slot.get("duration_minutes", ""),
                slot.get("status", "")
            ])


def export_excel(schedule: Dict[str, Any], path: str) -> None:
    """Export schedule to Excel format using openpyxl.

    Args:
        schedule: Schedule dictionary containing execution slots and metadata
        path: Output file path
    """
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise ImportError("openpyxl is required for Excel export. Install with: pip install openpyxl")

    Path(path).parent.mkdir(parents=True, exist_ok=True)

    execution_slots = schedule.get("execution_slots", [])

    wb = Workbook()
    ws = wb.active
    ws.title = "护理排班"

    # Styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin")
    )

    # Headers
    headers = [
        "日期", "班次", "护士ID", "护士姓名", "患者ID", "患者姓名",
        "医嘱ID", "医嘱名称", "执行时间", "持续时长(分钟)", "状态"
    ]
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = border

    # Data rows
    for row_idx, slot in enumerate(execution_slots, 2):
        ws.cell(row=row_idx, column=1, value=slot.get("day", "")).border = border
        ws.cell(row=row_idx, column=2, value=slot.get("shift_type", "")).border = border
        ws.cell(row=row_idx, column=3, value=slot.get("nurse_id", "")).border = border
        ws.cell(row=row_idx, column=4, value=slot.get("nurse_name", "")).border = border
        ws.cell(row=row_idx, column=5, value=slot.get("patient_id", "")).border = border
        ws.cell(row=row_idx, column=6, value=slot.get("patient_name", "")).border = border
        ws.cell(row=row_idx, column=7, value=slot.get("order_id", "")).border = border
        ws.cell(row=row_idx, column=8, value=slot.get("order_name", "")).border = border
        ws.cell(row=row_idx, column=9, value=slot.get("execution_time", "")).border = border
        ws.cell(row=row_idx, column=10, value=slot.get("duration_minutes", "")).border = border
        ws.cell(row=row_idx, column=11, value=slot.get("status", "")).border = border

    # Adjust column widths
    column_widths = [10, 8, 10, 12, 10, 12, 10, 15, 10, 15, 8]
    for i, width in enumerate(column_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width

    wb.save(path)


def export_pdf_report(schedule: Dict[str, Any], path: str) -> None:
    """Export schedule to PDF report using reportlab.

    Args:
        schedule: Schedule dictionary containing execution slots and metadata
        path: Output file path
    """
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.enums import TA_CENTER
    except ImportError:
        raise ImportError("reportlab is required for PDF export. Install with: pip install reportlab")

    Path(path).parent.mkdir(parents=True, exist_ok=True)

    execution_slots = schedule.get("execution_slots", [])
    summary = schedule.get("summary", {})

    # Create PDF
    doc = SimpleDocTemplate(path, pagesize=landscape(A4))
    elements = []
    styles = getSampleStyleSheet()

    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=20
    )
    elements.append(Paragraph("护理执行时间表", title_style))
    elements.append(Spacer(1, 10 * mm))

    # Summary section
    elements.append(Paragraph(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
    elements.append(Paragraph(f"总执行数: {len(execution_slots)}", styles['Normal']))
    elements.append(Spacer(1, 10 * mm))

    # Table data
    table_data = [["日期", "班次", "护士", "患者", "医嘱", "执行时间"]]

    for slot in execution_slots[:100]:  # Limit to first 100 rows for PDF
        table_data.append([
            slot.get("day", ""),
            slot.get("shift_type", ""),
            slot.get("nurse_name", slot.get("nurse_id", "")),
            slot.get("patient_name", slot.get("patient_id", "")),
            slot.get("order_name", slot.get("order_id", "")),
            slot.get("execution_time", "")
        ])

    # Create table
    table = Table(table_data, colWidths=[50, 50, 70, 70, 80, 60])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#4472C4")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
    ]))

    elements.append(table)

    # Build PDF
    doc.build(elements)


def export_schedule(schedule: Dict[str, Any], path: str, format: str = "json") -> None:
    """Export schedule to specified format.

    Args:
        schedule: Schedule dictionary
        path: Output file path
        format: Export format ("json", "csv", "excel", "pdf")
    """
    format_lower = format.lower()

    if format_lower == "json":
        export_json(schedule, path)
    elif format_lower == "csv":
        export_csv(schedule, path)
    elif format_lower == "excel":
        export_excel(schedule, path)
    elif format_lower == "pdf":
        export_pdf_report(schedule, path)
    else:
        raise ValueError(f"Unsupported format: {format}. Use json, csv, excel, or pdf.")