from app.database.db import db
from datetime import datetime

class SIMRequest(db.Model):
    __tablename__ = 'sim_request'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    agent_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    sim_serial = db.Column(db.String(100), unique=True)
    network = db.Column(db.String(50), nullable=False)  # Network detected from SIM prefix
    status = db.Column(db.String(20), default='PENDING')  # PENDING, APPROVED, REJECTED
    verification_status = db.Column(db.String(20), default='UNVERIFIED')
    retry_count = db.Column(db.Integer, default=0)  # Track retry attempts
    last_retry_date = db.Column(db.DateTime, nullable=True)  # Last retry date
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    rejection_reason = db.Column(db.String(500), nullable=True)  # Why it was rejected
    preregistration_id = db.Column(db.Integer, db.ForeignKey('preregistration.id'), nullable=True)