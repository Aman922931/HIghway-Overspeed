from pathlib import Path
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def build_challan(path: str, data: dict) -> str:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=42, rightMargin=42, topMargin=42, bottomMargin=42)
    styles = getSampleStyleSheet()
    title = ParagraphStyle('TitleX', parent=styles['Title'], alignment=TA_CENTER, fontSize=20, leading=24, spaceAfter=8)
    sub = ParagraphStyle('SubX', parent=styles['Normal'], alignment=TA_CENTER, textColor=colors.HexColor('#475569'), spaceAfter=18)
    story = [Paragraph('QUICK CHALLAN', title), Paragraph('Highway Overspeed Detection System • Academic Prototype', sub)]
    table_data = [
        ['Challan No.', data['challan_no']],
        ['Date & Time', data['timestamp']],
        ['Vehicle ID', f"V-{data['track_id']:04d}"],
        ['License Plate', data.get('plate') or 'Not detected / supplied'],
        ['Vehicle Type', data['vehicle_type'].title()],
        ['Recipient / Owner Name', data.get('owner_name') or 'Not supplied'],
        ['Email', data.get('email') or 'Not supplied'],
        ['Mobile', data.get('mobile') or 'Not supplied'],
        ['Speed Limit', f"{data['speed_limit']:.1f} km/h"],
        ['Measured Speed', f"{data['speed']:.1f} km/h"],
        ['Excess Speed', f"{max(0, data['speed'] - data['speed_limit']):.1f} km/h"],
        ['Fine Amount', f"₹ {data['fine']:.2f}"],
    ]
    t = Table(table_data, colWidths=[170, 320])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (0,-1), colors.HexColor('#e2e8f0')),
        ('TEXTCOLOR', (0,0), (-1,-1), colors.HexColor('#0f172a')),
        ('GRID', (0,0), (-1,-1), 0.6, colors.HexColor('#94a3b8')),
        ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME', (1,0), (1,-1), 'Helvetica'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story += [t, Spacer(1, 22), Paragraph('Generated automatically from the project detection event. This prototype is not a government-issued enforcement document.', styles['Italic'])]
    doc.build(story)
    return path
