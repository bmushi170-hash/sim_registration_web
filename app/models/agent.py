from app.database.db import db
from datetime import datetime

class Agent(db.Model):
    __tablename__ = 'agents'

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    region = db.Column(db.String, unique=True, nullable=True)
    phone_number = db.Column(db.String(20), unique=True, nullable=False)
    assigned_network = db.Column(db.String(50))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)