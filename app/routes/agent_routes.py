from flask import Blueprint, request, jsonify, session
from app.database.db import db
from app.models.preregistration import PreRegistration
from app.models.sim_request import SIMRequest
from app.models.user import User
from app.models.notification import Notification
from app.models.payment import Subscription, Payment
from app.services.telco_service import send_to_telco
from app.utils.sim_utils import detect_network_from_sim, validate_sim_for_network, is_valid_sim_format
from app.utils.auth_decorators import agent_required
from datetime import datetime, timedelta
from sqlalchemy import func

agent_bp = Blueprint('agent', __name__)


@agent_bp.route('/agent/scan', methods=['POST'])
@agent_required
def scan_qr():
    """Scan user QR code"""
    data = request.get_json()
    qr_code = data.get('qr_code')

    if not qr_code:
        return jsonify({'error': 'QR code required'}), 400

    prereg = PreRegistration.query.filter_by(qr_code=qr_code).first()

    if not prereg:
        return jsonify({'error': 'Invalid QR code'}), 404
    
    if prereg.status != 'PENDING':
        return jsonify({'error': f'QR code already {prereg.status}'}), 400

    user = User.query.get(prereg.user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    return jsonify({
        'message': 'User found',
        'user': {
            'id': user.id,
            'name': user.full_name,
            'nida': user.nida_number
        },
        'preregistration_id': prereg.id,
        'qr_code': qr_code
    }), 200


@agent_bp.route('/agent/register_sim', methods=['POST'])
@agent_required
def register_sim():
    """Register SIM for user"""
    data = request.get_json()

    preregistration_id = data.get('preregistration_id')
    sim_serial = data.get('sim_serial')

    if not preregistration_id or not sim_serial:
        return jsonify({'error': 'Missing required fields'}), 400
    
    # Validate SIM format
    if not is_valid_sim_format(sim_serial):
        return jsonify({'error': 'Invalid SIM serial format'}), 400

    prereg = PreRegistration.query.get(preregistration_id)
    if not prereg:
        return jsonify({'error': 'Pre-registration not found'}), 404
    
    if prereg.status != 'PENDING':
        return jsonify({'error': f'QR code already {prereg.status}'}), 400

    user = User.query.get(prereg.user_id)
    agent = User.query.get(session['user_id'])
    
    # Check agent subscription
    subscription = Subscription.query.filter_by(user_id=agent.id).first()
    if not subscription or not subscription.can_register_sim():
        return jsonify({'error': 'Agent subscription limit reached or expired'}), 403

    # Detect network from SIM serial
    network, prefix = detect_network_from_sim(sim_serial)
    if not network:
        return jsonify({'error': f'Unknown SIM prefix: {sim_serial[:6]}'}), 400
    
    # Validate SIM for network
    is_valid, message = validate_sim_for_network(network, sim_serial)
    if not is_valid:
        return jsonify({'error': message}), 400

    # Prepare payload for telco
    payload = {
        'full_name': user.full_name,
        'nida_number': user.nida_number,
        'sim_serial': sim_serial
    }

    # Send to telco
    telco_response = send_to_telco(network, payload)

    # Create SIM request
    sim_request = SIMRequest(
        user_id=user.id,
        agent_id=agent.id,
        sim_serial=sim_serial,
        network=network,
        status=telco_response.get('status', 'REJECTED'),
        verification_status=telco_response.get('status', 'REJECTED'),
        preregistration_id=preregistration_id,
        rejection_reason=telco_response.get('message', '')
    )

    # Mark preregistration as used
    prereg.status = 'USED'
    
    # Update subscription usage
    subscription.sims_used += 1
    
    db.session.add(sim_request)
    db.session.commit()
    
    # Create notification for user
    status_text = "approved" if telco_response.get('status') == 'APPROVED' else "rejected"
    notification = Notification(
        user_id=user.id,
        title=f'SIM Registration {status_text.upper()}',
        message=f'Your SIM registration has been {status_text}. {telco_response.get("message", "")}',
        type='success' if status_text == 'approved' else 'error',
        sim_request_id=sim_request.id
    )
    db.session.add(notification)
    db.session.commit()

    return jsonify({
        'message': f'SIM registration {status_text.lower()}',
        'sim_request_id': sim_request.id,
        'status': telco_response.get('status'),
        'details': telco_response.get('message')
    }), 201 if telco_response.get('status') == 'APPROVED' else 200


@agent_bp.route('/agent/retry-sim/<int:sim_id>', methods=['POST'])
@agent_required
def retry_sim_registration(sim_id):
    """Retry failed SIM registration"""
    sim_request = SIMRequest.query.get(sim_id)
    if not sim_request:
        return jsonify({'error': 'SIM request not found'}), 404
    
    if sim_request.agent_id != session['user_id']:
        return jsonify({'error': 'Access denied'}), 403
    
    if sim_request.status != 'REJECTED':
        return jsonify({'error': 'Can only retry rejected SIMs'}), 400
    
    # Check retry limit (max 3 retries)
    if sim_request.retry_count >= 3:
        return jsonify({'error': 'Retry limit exceeded (max 3 retries)'}), 400

    user = User.query.get(sim_request.user_id)
    
    payload = {
        'full_name': user.full_name,
        'nida_number': user.nida_number,
        'sim_serial': sim_request.sim_serial
    }
    
    # Retry telco registration
    telco_response = send_to_telco(sim_request.network, payload)
    
    # Update SIM request
    sim_request.status = telco_response.get('status', 'REJECTED')
    sim_request.verification_status = telco_response.get('status', 'REJECTED')
    sim_request.retry_count += 1
    sim_request.last_retry_date = datetime.utcnow()
    sim_request.rejection_reason = telco_response.get('message', '')
    
    db.session.commit()
    
    # Create notification
    status_text = "approved" if telco_response.get('status') == 'APPROVED' else "still rejected"
    notification = Notification(
        user_id=user.id,
        title=f'SIM Registration Retry - {status_text.upper()}',
        message=f'Your SIM registration retry has {status_text}.',
        type='success' if status_text == 'approved' else 'warning',
        sim_request_id=sim_request.id
    )
    db.session.add(notification)
    db.session.commit()

    return jsonify({
        'message': f'Retry {sim_request.retry_count}: {telco_response.get("status")}',
        'status': telco_response.get('status'),
        'retry_count': sim_request.retry_count,
        'details': telco_response.get('message')
    }), 200


@agent_bp.route('/agent/dashboard', methods=['GET'])
@agent_required
def get_agent_dashboard():
    """Get agent dashboard with stats"""
    agent_id = session['user_id']
    today = datetime.utcnow().date()
    
    # Today's registrations
    today_sims = SIMRequest.query.filter(
        SIMRequest.agent_id == agent_id,
        func.date(SIMRequest.created_at) == today
    ).all()
    
    today_approved = len([s for s in today_sims if s.status == 'APPROVED'])
    today_rejected = len([s for s in today_sims if s.status == 'REJECTED'])
    today_pending = len([s for s in today_sims if s.status == 'PENDING'])
    
    # Recent SIMs (last 7 days)
    recent_sims = SIMRequest.query.filter(
        SIMRequest.agent_id == agent_id,
        SIMRequest.created_at >= datetime.utcnow() - timedelta(days=7)
    ).order_by(SIMRequest.created_at.desc()).limit(10).all()
    
    # Total stats
    total_sims = SIMRequest.query.filter_by(agent_id=agent_id).count()
    total_approved = SIMRequest.query.filter_by(agent_id=agent_id, status='APPROVED').count()
    total_rejected = SIMRequest.query.filter_by(agent_id=agent_id, status='REJECTED').count()
    
    # Per network stats
    network_stats = db.session.query(
        SIMRequest.network,
        func.count(SIMRequest.id).label('total'),
        func.sum((SIMRequest.status == 'APPROVED').cast(db.Integer)).label('approved')
    ).filter(SIMRequest.agent_id == agent_id).group_by(SIMRequest.network).all()
    
    # Subscription info
    subscription = Subscription.query.filter_by(user_id=agent_id).first()
    
    recent_data = []
    for sim in recent_sims:
        user = User.query.get(sim.user_id)
        recent_data.append({
            'id': sim.id,
            'user': user.full_name if user else 'Unknown',
            'sim_serial': sim.sim_serial,
            'network': sim.network,
            'status': sim.status,
            'created_at': sim.created_at.isoformat()
        })
    
    return jsonify({
        'today': {
            'total': len(today_sims),
            'approved': today_approved,
            'rejected': today_rejected,
            'pending': today_pending
        },
        'total': {
            'registered': total_sims,
            'approved': total_approved,
            'rejected': total_rejected,
            'success_rate': round((total_approved / total_sims * 100) if total_sims > 0 else 0, 2)
        },
        'network_stats': [
            {
                'network': stat[0],
                'total': stat[1],
                'approved': stat[2] or 0
            } for stat in network_stats
        ],
        'recent_sims': recent_data,
        'subscription': subscription.to_dict() if subscription else None
    }), 200


@agent_bp.route('/agent/sims', methods=['GET'])
@agent_required
def get_agent_sims():
    """Get all SIMs registered by agent with filtering"""
    agent_id = session['user_id']
    
    # Get filter parameters
    status = request.args.get('status', type=str)
    network = request.args.get('network', type=str)
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    query = SIMRequest.query.filter_by(agent_id=agent_id)
    
    if status:
        query = query.filter_by(status=status)
    if network:
        query = query.filter_by(network=network)
    
    sims = query.order_by(SIMRequest.created_at.desc()).paginate(
        page=page, per_page=per_page
    )
    
    data = []
    for sim in sims.items:
        user = User.query.get(sim.user_id)
        data.append({
            'id': sim.id,
            'user': user.full_name if user else 'Unknown',
            'nida': user.nida_number if user else 'N/A',
            'sim_serial': sim.sim_serial,
            'network': sim.network,
            'status': sim.status,
            'retry_count': sim.retry_count,
            'rejection_reason': sim.rejection_reason,
            'created_at': sim.created_at.isoformat()
        })
    
    return jsonify({
        'sims': data,
        'total': sims.total,
        'pages': sims.pages
    }), 200
