from app.database.db import db
from datetime import datetime, timedelta

class Payment(db.Model):
    __tablename__ = 'payments'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    payment_type = db.Column(db.String(50), nullable=False)  # REGISTRATION, SUBSCRIPTION, FAST_SERVICE
    description = db.Column(db.String(200), nullable=True)
    status = db.Column(db.String(20), default='PENDING')  # PENDING, COMPLETED, FAILED
    transaction_id = db.Column(db.String(100), unique=True, nullable=True)
    transaction_ref = db.Column(db.String(100), unique=True)
    sim_request_id = db.Column(db.Integer, db.ForeignKey('sim_request.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'amount': self.amount,
            'payment_type': self.payment_type,
            'status': self.status,
            'created_at': self.created_at.isoformat()
        }


class Subscription(db.Model):
    __tablename__ = 'subscriptions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # Agent subscription
    plan_type = db.Column(db.String(50), default='BASIC')  # BASIC, PREMIUM, ENTERPRISE
    status = db.Column(db.String(20), default='ACTIVE')  # ACTIVE, INACTIVE, EXPIRED
    start_date = db.Column(db.DateTime, default=datetime.utcnow)
    end_date = db.Column(db.DateTime, default=lambda: datetime.utcnow() + timedelta(days=30))
    sims_limit = db.Column(db.Integer, default=100)  # Limit of SIMs per month
    sims_used = db.Column(db.Integer, default=0)
    price_per_sim = db.Column(db.Float, default=0.0)  # Cost per SIM registration
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def is_expired(self):
        return datetime.utcnow() > self.end_date
    
    def can_register_sim(self):
        return not self.is_expired() and self.sims_used < self.sims_limit
    
    def to_dict(self):
        return {
            'id': self.id,
            'plan_type': self.plan_type,
            'status': self.status,
            'sims_limit': self.sims_limit,
            'sims_used': self.sims_used,
            'end_date': self.end_date.isoformat()
        }