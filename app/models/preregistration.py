from app.database.db import db
from datetime import datetime

class PreRegistration(db.Model):
    __tablename__ = 'preregistration'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    qr_code = db.Column(db.String(255), unique=True)
    status = db.Column(db.String(20), default='PENDING')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    qr_image_path = db.Column(db.String(200))