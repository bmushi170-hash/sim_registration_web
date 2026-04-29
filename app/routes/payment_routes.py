from flask import Blueprint, request, jsonify, session
from app.database.db import db
from app.models.payment import Payment, Subscription
from app.models.user import User
from app.utils.auth_decorators import login_required, agent_required, admin_required
from datetime import datetime, timedelta
import uuid
import hashlib

payment_bp = Blueprint('payment', __name__)

# Pricing configuration
PRICING = {
    'BASIC': {'monthly_limit': 100, 'price': 0.0, 'per_sim': 0.0},
    'PREMIUM': {'monthly_limit': 500, 'price': 5000.0, 'per_sim': 100.0},
    'ENTERPRISE': {'monthly_limit': 5000, 'price': 25000.0, 'per_sim': 50.0}
}

# ======================== SUBSCRIPTION MANAGEMENT ========================

@payment_bp.route('/subscription/plans', methods=['GET'])
def get_subscription_plans():
    """Get available subscription plans"""
    plans = []
    for plan_type, details in PRICING.items():
        plans.append({
            'plan_type': plan_type,
            'monthly_limit': details['monthly_limit'],
            'price_per_month': details['price'],
            'price_per_sim': details['per_sim'],
            'description': f"{details['monthly_limit']} SIMs/month at {details['price']} per month"
        })
    return jsonify({'plans': plans}), 200


@payment_bp.route('/subscription/current', methods=['GET'])
@login_required
def get_current_subscription():
    """Get current subscription for logged-in user"""
    user_id = session.get('user_id')
    user = User.query.get(user_id)
    
    if user.role != 'agent':
        return jsonify({'error': 'Only agents have subscriptions'}), 403
    
    subscription = Subscription.query.filter_by(user_id=user_id).first()
    
    if not subscription:
        return jsonify({'error': 'No active subscription'}), 404
    
    return jsonify({
        'subscription': subscription.to_dict(),
        'is_expired': subscription.is_expired(),
        'can_register': subscription.can_register_sim()
    }), 200


@payment_bp.route('/subscription/upgrade', methods=['POST'])
@agent_required
def upgrade_subscription():
    """Upgrade or renew agent subscription"""
    user_id = session.get('user_id')
    data = request.get_json()
    plan_type = data.get('plan_type', 'BASIC')
    
    if plan_type not in PRICING:
        return jsonify({'error': 'Invalid plan type'}), 400
    
    # Check if agent already has subscription
    existing_sub = Subscription.query.filter_by(user_id=user_id).first()
    
    # Create payment record
    price = PRICING[plan_type]['price']
    payment = Payment(
        user_id=user_id,
        amount=price,
        payment_type='SUBSCRIPTION',
        description=f"Subscription upgrade to {plan_type}",
        transaction_ref=str(uuid.uuid4()),
        status='COMPLETED'
    )
    db.session.add(payment)
    
    if existing_sub:
        # Renew existing subscription
        existing_sub.plan_type = plan_type
        existing_sub.status = 'ACTIVE'
        existing_sub.start_date = datetime.utcnow()
        existing_sub.end_date = datetime.utcnow() + timedelta(days=30)
        existing_sub.sims_limit = PRICING[plan_type]['monthly_limit']
        existing_sub.sims_used = 0
        existing_sub.price_per_sim = PRICING[plan_type]['per_sim']
    else:
        # Create new subscription
        new_sub = Subscription(
            user_id=user_id,
            plan_type=plan_type,
            sims_limit=PRICING[plan_type]['monthly_limit'],
            price_per_sim=PRICING[plan_type]['per_sim']
        )
        db.session.add(new_sub)
    
    db.session.commit()
    
    return jsonify({
        'message': f'Successfully upgraded to {plan_type} plan',
        'amount_charged': price,
        'subscription': Subscription.query.filter_by(user_id=user_id).first().to_dict()
    }), 200


@payment_bp.route('/subscription/cancel', methods=['POST'])
@agent_required
def cancel_subscription():
    """Cancel agent subscription"""
    user_id = session.get('user_id')
    subscription = Subscription.query.filter_by(user_id=user_id).first()
    
    if not subscription:
        return jsonify({'error': 'No active subscription'}), 404
    
    subscription.status = 'INACTIVE'
    db.session.commit()
    
    return jsonify({'message': 'Subscription cancelled'}), 200


# ======================== PAYMENT FOR SIM REGISTRATION ========================

@payment_bp.route('/charge-sim-registration', methods=['POST'])
@agent_required
def charge_sim_registration():
    """Charge for SIM registration based on subscription"""
    user_id = session.get('user_id')
    data = request.get_json()
    sim_request_id = data.get('sim_request_id')
    
    # Get subscription
    subscription = Subscription.query.filter_by(user_id=user_id).first()
    
    if not subscription:
        return jsonify({'error': 'No active subscription. Please upgrade first.'}), 402
    
    if subscription.is_expired():
        return jsonify({'error': 'Subscription expired. Please renew.'}), 402
    
    if not subscription.can_register_sim():
        return jsonify({'error': 'Monthly SIM limit reached'}), 402
    
    # Calculate charge
    per_sim_charge = subscription.price_per_sim
    
    # Create payment record
    payment = Payment(
        user_id=user_id,
        amount=per_sim_charge,
        payment_type='REGISTRATION',
        description=f"SIM Registration charge",
        transaction_ref=str(uuid.uuid4()),
        sim_request_id=sim_request_id,
        status='COMPLETED'
    )
    db.session.add(payment)
    
    # Update subscription usage
    subscription.sims_used += 1
    db.session.commit()
    
    return jsonify({
        'message': 'SIM registration charge processed',
        'amount_charged': per_sim_charge,
        'total_charged_this_month': subscription.sims_used * per_sim_charge,
        'sims_remaining': subscription.sims_limit - subscription.sims_used
    }), 200


# ======================== PAYMENT HISTORY ========================

@payment_bp.route('/history', methods=['GET'])
@login_required
def get_payment_history():
    """Get payment history for user"""
    user_id = session.get('user_id')
    per_page = request.args.get('per_page', 20, type=int)
    page = request.args.get('page', 1, type=int)
    
    payments = Payment.query.filter_by(user_id=user_id).order_by(
        Payment.created_at.desc()
    ).paginate(page=page, per_page=per_page)
    
    return jsonify({
        'payments': [p.to_dict() for p in payments.items],
        'total': payments.total,
        'pages': payments.pages,
        'current_page': page
    }), 200


@payment_bp.route('/stats', methods=['GET'])
@admin_required
def get_payment_stats():
    """Get payment statistics for admin"""
    # Total revenue
    total_revenue = db.session.query(db.func.sum(Payment.amount)).filter(
        Payment.status == 'COMPLETED'
    ).scalar() or 0
    
    # Revenue by type
    revenue_by_type = {}
    for payment_type in ['REGISTRATION', 'SUBSCRIPTION', 'FAST_SERVICE']:
        amount = db.session.query(db.func.sum(Payment.amount)).filter(
            Payment.payment_type == payment_type,
            Payment.status == 'COMPLETED'
        ).scalar() or 0
        revenue_by_type[payment_type] = amount
    
    # Total active agents with subscriptions
    active_agents = Subscription.query.filter(
        Subscription.status == 'ACTIVE',
        Subscription.end_date > datetime.utcnow()
    ).count()
    
    # Subscription breakdown
    sub_breakdown = {}
    for plan_type in ['BASIC', 'PREMIUM', 'ENTERPRISE']:
        count = Subscription.query.filter(
            Subscription.plan_type == plan_type,
            Subscription.status == 'ACTIVE'
        ).count()
        sub_breakdown[plan_type] = count
    
    return jsonify({
        'total_revenue': total_revenue,
        'revenue_by_type': revenue_by_type,
        'active_subscriptions': active_agents,
        'subscription_breakdown': sub_breakdown
    }), 200


@payment_bp.route('/admin/pending-payments', methods=['GET'])
@admin_required
def get_pending_payments():
    """Get all pending payments (for payment processing)"""
    per_page = request.args.get('per_page', 50, type=int)
    page = request.args.get('page', 1, type=int)
    
    payments = Payment.query.filter_by(status='PENDING').order_by(
        Payment.created_at.desc()
    ).paginate(page=page, per_page=per_page)
    
    payment_list = []
    for p in payments.items:
        user = User.query.get(p.user_id)
        payment_list.append({
            'id': p.id,
            'user_name': user.full_name,
            'amount': p.amount,
            'type': p.payment_type,
            'created_at': p.created_at.isoformat()
        })
    
    return jsonify({
        'payments': payment_list,
        'total': payments.total,
        'pages': payments.pages
    }), 200
