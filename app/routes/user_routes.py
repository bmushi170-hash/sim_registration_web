from flask import Blueprint, session, jsonify, request
from app.database.db import db
from app.models.preregistration import PreRegistration
from app.models.sim_request import SIMRequest
from app.models.notification import Notification
from app.models.user import User
from app.utils.qr_generator import generate_qr_code
from app.utils.auth_decorators import user_required
import uuid
from datetime import datetime, timedelta
from sqlalchemy import func

user_bp = Blueprint('user', __name__)


@user_bp.route('/user/pre_register', methods=['POST'])
@user_required
def pre_register():
    """Generate QR code for pre-registration"""
    user_id = session['user_id']

    # Generate unique QR code
    qr_code = str(uuid.uuid4())
    file_name = f'{qr_code}.png'
    qr_path = generate_qr_code(qr_code, file_name)

    # Check if user has active QR (not used yet)
    existing_prereg = PreRegistration.query.filter_by(
        user_id=user_id, 
        status='PENDING'
    ).first()
    
    if existing_prereg:
        # Return existing active QR
        return jsonify({
            'qr_code': existing_prereg.qr_code,
            'qr_image': existing_prereg.qr_image_path,
            'status': existing_prereg.status,
            'message': 'You already have an active QR code'
        }), 200

    # Create new preregistration
    prereg = PreRegistration(
        user_id=user_id,
        qr_code=qr_code,
        qr_image_path=qr_path
    )
    db.session.add(prereg)
    db.session.commit()

    return jsonify({
        'qr_code': qr_code,
        'qr_image': qr_path,
        'preregistration_id': prereg.id,
        'status': 'PENDING'
    }), 201


@user_bp.route('/user/qr-status', methods=['GET'])
@user_required
def get_qr_status():
    """Get user's QR code status"""
    user_id = session['user_id']
    
    # Get active QR
    active_qr = PreRegistration.query.filter_by(
        user_id=user_id,
        status='PENDING'
    ).first()
    
    # Get used QRs
    used_qrs = PreRegistration.query.filter_by(
        user_id=user_id,
        status='USED'
    ).all()
    
    return jsonify({
        'active_qr': {
            'qr_code': active_qr.qr_code,
            'qr_image': active_qr.qr_image_path,
            'created_at': active_qr.created_at.isoformat()
        } if active_qr else None,
        'used_qrs_count': len(used_qrs)
    }), 200


@user_bp.route('/user/sim-history', methods=['GET'])
@user_required
def get_sim_history():
    """Get user's SIM registration history"""
    user_id = session['user_id']
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    # Get user's SIM requests
    sims = SIMRequest.query.filter_by(user_id=user_id).order_by(
        SIMRequest.created_at.desc()
    ).paginate(page=page, per_page=per_page)
    
    data = []
    for sim in sims.items:
        agent = User.query.get(sim.agent_id)
        data.append({
            'id': sim.id,
            'sim_serial': sim.sim_serial,
            'network': sim.network,
            'status': sim.status,
            'agent': agent.full_name if agent else 'Unknown',
            'rejection_reason': sim.rejection_reason,
            'retry_count': sim.retry_count,
            'created_at': sim.created_at.isoformat(),
            'updated_at': sim.updated_at.isoformat()
        })
    
    return jsonify({
        'sim_history': data,
        'total': sims.total,
        'pages': sims.pages
    }), 200


@user_bp.route('/user/notifications', methods=['GET'])
@user_required
def get_notifications():
    """Get user notifications"""
    user_id = session['user_id']
    unread_only = request.args.get('unread', False, type=bool)
    
    query = Notification.query.filter_by(user_id=user_id)
    
    if unread_only:
        query = query.filter_by(read=False)
    
    notifications = query.order_by(Notification.created_at.desc()).all()
    
    data = [notif.to_dict() for notif in notifications]
    
    return jsonify({
        'notifications': data,
        'unread_count': Notification.query.filter_by(user_id=user_id, read=False).count()
    }), 200


@user_bp.route('/user/notifications/<int:notif_id>/read', methods=['PATCH'])
@user_required
def mark_notification_read(notif_id):
    """Mark notification as read"""
    user_id = session['user_id']
    
    notification = Notification.query.get(notif_id)
    if not notification or notification.user_id != user_id:
        return jsonify({'error': 'Notification not found'}), 404
    
    notification.read = True
    db.session.commit()
    
    return jsonify({'message': 'Notification marked as read'}), 200


@user_bp.route('/user/dashboard', methods=['GET'])
@user_required
def get_user_dashboard():
    """Get user dashboard with stats"""
    user_id = session['user_id']
    
    # Get user info
    user = User.query.get(user_id)
    
    # Get total SIMs registered
    total_sims = SIMRequest.query.filter_by(user_id=user_id).count()
    approved_sims = SIMRequest.query.filter_by(user_id=user_id, status='APPROVED').count()
    rejected_sims = SIMRequest.query.filter_by(user_id=user_id, status='REJECTED').count()
    pending_sims = SIMRequest.query.filter_by(user_id=user_id, status='PENDING').count()
    
    # Get recent SIMs
    recent_sims = SIMRequest.query.filter_by(user_id=user_id).order_by(
        SIMRequest.created_at.desc()
    ).limit(5).all()
    
    recent_data = []
    for sim in recent_sims:
        agent = User.query.get(sim.agent_id)
        recent_data.append({
            'id': sim.id,
            'sim_serial': sim.sim_serial,
            'network': sim.network,
            'status': sim.status,
            'agent': agent.full_name if agent else 'Unknown',
            'created_at': sim.created_at.isoformat()
        })
    
    # Get unread notifications
    unread_notifications = Notification.query.filter_by(
        user_id=user_id,
        read=False
    ).count()
    
    # Get active QR
    active_qr = PreRegistration.query.filter_by(
        user_id=user_id,
        status='PENDING'
    ).first()
    
    return jsonify({
        'user': {
            'full_name': user.full_name,
            'nida_number': user.nida_number
        },
        'sims': {
            'total': total_sims,
            'approved': approved_sims,
            'rejected': rejected_sims,
            'pending': pending_sims,
            'success_rate': round((approved_sims / total_sims * 100) if total_sims > 0 else 0, 2)
        },
        'recent_sims': recent_data,
        'unread_notifications': unread_notifications,
        'active_qr': {
            'qr_code': active_qr.qr_code,
            'qr_image': active_qr.qr_image_path
        } if active_qr else None
    }), 200
