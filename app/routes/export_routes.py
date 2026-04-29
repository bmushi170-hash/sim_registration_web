from flask import Blueprint, request, send_file, jsonify
from app.database.db import db
from app.models.sim_request import SIMRequest
from app.models.user import User
from app.models.payment import Payment, Subscription
from app.utils.auth_decorators import admin_required
from datetime import datetime, timedelta
import csv
import io

export_bp = Blueprint('export', __name__)


@export_bp.route('/admin/export/sim-history-csv', methods=['GET'])
@admin_required
def export_sim_history_csv():
    """Export SIM registration history as CSV"""
    from_date = request.args.get('from_date')
    to_date = request.args.get('to_date')
    
    query = SIMRequest.query
    
    if from_date:
        query = query.filter(SIMRequest.created_at >= datetime.fromisoformat(from_date))
    if to_date:
        query = query.filter(SIMRequest.created_at <= datetime.fromisoformat(to_date))
    
    sim_requests = query.all()
    
    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow(['User', 'NIDA', 'Agent', 'Network', 'SIM Serial', 'Status', 'Date', 'Retry Count'])
    
    for sim in sim_requests:
        user = User.query.get(sim.user_id)
        agent = User.query.get(sim.agent_id)
        writer.writerow([
            user.full_name,
            user.nida_number,
            agent.full_name if agent else 'N/A',
            sim.network,
            sim.sim_serial,
            sim.status,
            sim.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            sim.retry_count
        ])
    
    # Create response
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'sim_history_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )


@export_bp.route('/admin/export/sim-history-pdf', methods=['GET'])
@admin_required
def export_sim_history_pdf():
    """Export SIM registration history as PDF"""
    try:
        from reportlab.lib.pagesizes import letter, A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
        from reportlab.lib.units import inch
    except ImportError:
        return jsonify({'error': 'PDF export not available. Install reportlab.'}), 503
    
    from_date = request.args.get('from_date')
    to_date = request.args.get('to_date')
    
    query = SIMRequest.query
    
    if from_date:
        query = query.filter(SIMRequest.created_at >= datetime.fromisoformat(from_date))
    if to_date:
        query = query.filter(SIMRequest.created_at <= datetime.fromisoformat(to_date))
    
    sim_requests = query.order_by(SIMRequest.created_at.desc()).limit(500).all()
    
    # Create PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    elements = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#2563eb'),
        spaceAfter=30,
        alignment=1
    )
    
    # Title
    elements.append(Paragraph('SIM Registration History Report', title_style))
    elements.append(Spacer(1, 0.3*inch))
    
    # Report info
    date_str = f"{from_date or 'All dates'} to {to_date or 'Today'}"
    info_style = ParagraphStyle('Info', parent=styles['Normal'], fontSize=10, textColor=colors.grey)
    elements.append(Paragraph(f'<b>Report Generated:</b> {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', info_style))
    elements.append(Paragraph(f'<b>Period:</b> {date_str}', info_style))
    elements.append(Paragraph(f'<b>Total Records:</b> {len(sim_requests)}', info_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Create table data
    table_data = [['User', 'Agent', 'Network', 'Status', 'Date']]
    
    for sim in sim_requests:
        user = User.query.get(sim.user_id)
        agent = User.query.get(sim.agent_id)
        table_data.append([
            user.full_name[:20],
            agent.full_name[:20] if agent else 'N/A',
            sim.network,
            sim.status,
            sim.created_at.strftime('%Y-%m-%d')
        ])
    
    # Create table
    table = Table(table_data, colWidths=[1.5*inch, 1.5*inch, 1*inch, 1.2*inch, 1.3*inch])
    
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2563eb')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f0f0f0')])
    ]))
    
    elements.append(table)
    
    # Build PDF
    doc.build(elements)
    buffer.seek(0)
    
    return send_file(
        buffer,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f'sim_history_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf'
    )


@export_bp.route('/admin/export/payment-report-csv', methods=['GET'])
@admin_required
def export_payment_report_csv():
    """Export payment report as CSV"""
    from_date = request.args.get('from_date')
    to_date = request.args.get('to_date')
    
    query = Payment.query.filter_by(status='COMPLETED')
    
    if from_date:
        query = query.filter(Payment.created_at >= datetime.fromisoformat(from_date))
    if to_date:
        query = query.filter(Payment.created_at <= datetime.fromisoformat(to_date))
    
    payments = query.all()
    
    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow(['User', 'Type', 'Amount', 'Status', 'Date'])
    
    total = 0
    for payment in payments:
        user = User.query.get(payment.user_id)
        writer.writerow([
            user.full_name,
            payment.payment_type,
            f"{payment.amount:,.2f}",
            payment.status,
            payment.created_at.strftime('%Y-%m-%d %H:%M:%S')
        ])
        total += payment.amount
    
    writer.writerow([])
    writer.writerow(['TOTAL REVENUE', '', f"{total:,.2f}", '', ''])
    
    # Create response
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'payment_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )


@export_bp.route('/admin/export/subscription-report-csv', methods=['GET'])
@admin_required
def export_subscription_report_csv():
    """Export subscription report as CSV"""
    subscriptions = Subscription.query.all()
    
    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow(['Agent', 'Plan', 'Status', 'SIMs Used', 'SIMs Limit', 'End Date'])
    
    for sub in subscriptions:
        user = User.query.get(sub.user_id)
        writer.writerow([
            user.full_name,
            sub.plan_type,
            sub.status,
            sub.sims_used,
            sub.sims_limit,
            sub.end_date.strftime('%Y-%m-%d')
        ])
    
    # Create response
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'subscription_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )

#testin sync
@export_bp.route('/admin/export/analytics-report-pdf', methods=['GET'])
@admin_required
def export_analytics_report_pdf():
    """Export full analytics report as PDF"""
    try:
        from reportlab.lib.pagesizes import letter, A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
        from reportlab.lib.units import inch
    except ImportError:
        return jsonify({'error': 'PDF export not available. Install reportlab.'}), 503
    
    # Create PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    elements = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#2563eb'),
        spaceAfter=20,
        alignment=1
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#2563eb'),
        spaceAfter=10,
        spaceBefore=10
    )
    
    # Title
    elements.append(Paragraph('System Analytics Report', title_style))
    elements.append(Spacer(1, 0.1*inch))
    
    # System Stats
    from app.models.sim_request import SIMRequest
    from sqlalchemy import func
    
    total_agents = User.query.filter_by(role='agent').count()
    active_agents = User.query.filter_by(role='agent', is_active=True).count()
    total_users = User.query.filter_by(role='user').count()
    
    total_sims = SIMRequest.query.count()
    approved_sims = SIMRequest.query.filter_by(status='APPROVED').count()
    rejected_sims = SIMRequest.query.filter_by(status='REJECTED').count()
    pending_sims = SIMRequest.query.filter_by(status='PENDING').count()
    
    success_rate = round((approved_sims / total_sims * 100), 2) if total_sims > 0 else 0
    
    elements.append(Paragraph('System Overview', heading_style))
    
    system_data = [
        ['Metric', 'Value'],
        ['Total Agents', str(total_agents)],
        ['Active Agents', str(active_agents)],
        ['Total Users', str(total_users)],
        ['Total SIM Registrations', str(total_sims)],
        ['Approved SIMs', str(approved_sims)],
        ['Rejected SIMs', str(rejected_sims)],
        ['Pending SIMs', str(pending_sims)],
        ['Success Rate', f'{success_rate}%'],
    ]
    
    system_table = Table(system_data, colWidths=[3*inch, 2*inch])
    system_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2563eb')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 11),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f0f0f0')])
    ]))
    
    elements.append(system_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Revenue Stats
    total_revenue = db.session.query(db.func.sum(Payment.amount)).filter(
        Payment.status == 'COMPLETED'
    ).scalar() or 0
    
    elements.append(Paragraph('Revenue', heading_style))
    
    revenue_data = [
        ['Revenue Type', 'Amount'],
        ['Total Revenue', f'{total_revenue:,.2f}'],
        ['From Subscriptions', f'{db.session.query(db.func.sum(Payment.amount)).filter(Payment.payment_type == "SUBSCRIPTION", Payment.status == "COMPLETED").scalar() or 0:,.2f}'],
        ['From Registrations', f'{db.session.query(db.func.sum(Payment.amount)).filter(Payment.payment_type == "REGISTRATION", Payment.status == "COMPLETED").scalar() or 0:,.2f}']
    ]
    
    revenue_table = Table(revenue_data, colWidths=[3*inch, 2*inch])
    revenue_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#10b981')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 11),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f0f0f0')])
    ]))
    
    elements.append(revenue_table)
    elements.append(Spacer(1, 0.2*inch))
    
    # Footer
    footer_style = ParagraphStyle('Footer', parent=styles['Normal'], fontSize=9, textColor=colors.grey, alignment=1)
    elements.append(Spacer(1, 0.3*inch))
    elements.append(Paragraph(f'<i>Generated on {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</i>', footer_style))
    
    # Build PDF
    doc.build(elements)
    buffer.seek(0)
    
    return send_file(
        buffer,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f'analytics_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf'
    )
