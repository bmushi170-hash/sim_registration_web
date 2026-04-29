from flask import Blueprint, session, jsonify, request
from app.database.db import db
from app.models.user import User
from app.models.sim_request import SIMRequest
from app.models.payment import Subscription
from app.models.notification import Notification
from app.utils.auth_decorators import admin_required
from werkzeug.security import generate_password_hash
from datetime import datetime, timedelta
from sqlalchemy import func

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/admin/create-agent', methods=['POST'])
@admin_required
def create_agent():
    """Create a new agent"""
    data = request.get_json()

    full_name = data.get('full_name')
    nida = data.get('nida_number')
    password = data.get('password')
    network = data.get('network', '')

    if not full_name or not nida or not password:
        return jsonify({"error": "Missing required fields"}), 400
    
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400

    # Check for duplicate NIDA
    existing = User.query.filter_by(nida_number=nida.upper()).first()
    if existing:
        return jsonify({'error': 'NIDA already registered'}), 409

    hashed_password = generate_password_hash(password)

    agent = User(
        full_name=full_name,
        nida_number=nida.upper(),
        password_hash=hashed_password,
        role='agent',
        is_active=True,
        assigned_network=network
    )
    
    db.session.add(agent)
    db.session.commit()
    
    # Create default subscription for new agent
    subscription = Subscription(
        user_id=agent.id,
        plan_type='BASIC',
        status='ACTIVE'
    )
    db.session.add(subscription)
    db.session.commit()

    return jsonify({'message': 'Agent created successfully', 'agent_id': agent.id}), 201


@admin_bp.route('/admin/agents', methods=['GET'])
@admin_required
def get_agents():
    """Get all agents with detailed info"""
    agents = User.query.filter_by(role='agent').all()

    data = []
    for agent in agents:
        # Get agent stats
        sim_count = SIMRequest.query.filter_by(agent_id=agent.id).count()
        approved_count = SIMRequest.query.filter_by(agent_id=agent.id, status='APPROVED').count()
        
        subscription = Subscription.query.filter_by(user_id=agent.id).first()
        
        data.append({
            'id': agent.id,
            'name': agent.full_name,
            'nida': agent.nida_number,
            'is_active': agent.is_active,
            'network': agent.assigned_network,
            'total_sims': sim_count,
            'approved_sims': approved_count,
            'subscription': subscription.to_dict() if subscription else None,
            'created_at': agent.created_at.isoformat()
        })

    return jsonify({'agents': data}), 200


@admin_bp.route('/admin/agent/<int:agent_id>', methods=['PATCH'])
@admin_required
def update_agent(agent_id):
    """Update agent status or network"""
    agent = User.query.get(agent_id)
    if not agent or agent.role != 'agent':
        return jsonify({'error': 'Agent not found'}), 404

    data = request.get_json()
    
    if 'is_active' in data:
        agent.is_active = data.get('is_active')
    
    if 'assigned_network' in data:
        agent.assigned_network = data.get('assigned_network')

    db.session.commit()

    return jsonify({'message': 'Agent updated successfully'}), 200


@admin_bp.route('/admin/agent/<int:agent_id>', methods=['DELETE'])
@admin_required
def delete_agent(agent_id):
    """Delete an agent"""
    agent = User.query.get(agent_id)
    if not agent or agent.role != 'agent':
        return jsonify({'error': 'Agent not found'}), 404
    
    # Don't delete, just deactivate
    agent.is_active = False
    db.session.commit()

    return jsonify({'message': 'Agent deleted successfully'}), 200


@admin_bp.route('/admin/user/<int:user_id>/role', methods=['PATCH'])
@admin_required
def change_role(user_id):
    """Change user role to admin"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    user.role = 'admin'
    db.session.commit()

    return jsonify({'message': 'User promoted to admin'}), 200


@admin_bp.route('/admin/dashboard-stats', methods=['GET'])
@admin_required
def get_dashboard_stats():
    """Get admin dashboard statistics"""
    # Total agents
    total_agents = User.query.filter_by(role='agent').count()
    active_agents = User.query.filter_by(role='agent', is_active=True).count()
    
    # Total users
    total_users = User.query.filter_by(role='user').count()
    
    # SIM stats
    total_sims = SIMRequest.query.count()
    approved_sims = SIMRequest.query.filter_by(status='APPROVED').count()
    rejected_sims = SIMRequest.query.filter_by(status='REJECTED').count()
    pending_sims = SIMRequest.query.filter_by(status='PENDING').count()
    
    # Success rate
    success_rate = (approved_sims / total_sims * 100) if total_sims > 0 else 0
    
    # Per network stats
    network_stats = db.session.query(
        SIMRequest.network,
        func.count(SIMRequest.id).label('total'),
        func.sum((SIMRequest.status == 'APPROVED').cast(db.Integer)).label('approved')
    ).group_by(SIMRequest.network).all()
    
    return jsonify({
        'agents': {
            'total': total_agents,
            'active': active_agents
        },
        'users': {
            'total': total_users
        },
        'sims': {
            'total': total_sims,
            'approved': approved_sims,
            'rejected': rejected_sims,
            'pending': pending_sims,
            'success_rate': round(success_rate, 2)
        },
        'network_stats': [
            {
                'network': stat[0],
                'total': stat[1],
                'approved': stat[2] or 0
            } for stat in network_stats
        ]
    }), 200


@admin_bp.route('/admin/sim-history', methods=['GET'])
@admin_required
def get_sim_history():
    """Get SIM registration history"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    sim_requests = SIMRequest.query.order_by(SIMRequest.created_at.desc()).paginate(
        page=page, per_page=per_page
    )
    
    data = []
    for sim in sim_requests.items:
        user = User.query.get(sim.user_id)
        agent = User.query.get(sim.agent_id)
        
        data.append({
            'id': sim.id,
            'user': user.full_name if user else 'Unknown',
            'agent': agent.full_name if agent else 'Unknown',
            'sim_serial': sim.sim_serial,
            'network': sim.network,
            'status': sim.status,
            'created_at': sim.created_at.isoformat()
        })
    
    return jsonify({
        'sim_history': data,
        'total': sim_requests.total,
        'pages': sim_requests.pages
    }), 200
