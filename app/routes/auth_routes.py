from flask import Blueprint, request, jsonify, session
from app.database.db import db
from app.models.user import User
from werkzeug.security import generate_password_hash, check_password_hash

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/auth/register', methods=['POST'])
def register():
    data = request.get_json()

    full_name = data.get('full_name')
    nida = data.get('nida_number')
    password = data.get('password')
    role = data.get('role', 'user')  # by default it becomes user

    # Validation
    if not full_name or not nida or not password:
        return jsonify({'error': 'All fields are required'}), 400
    
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    
    if len(nida) < 10:
        return jsonify({'error': 'Invalid NIDA number'}), 400

    # Normalize NIDA
    nida = nida.strip()

    # Check for duplicate NIDA
    existing_user = User.query.filter_by(nida_number=nida).first()

    if existing_user:
        return jsonify({'error': 'This NIDA is already registered. Please login instead.'}), 409

    try:
        hashed_password = generate_password_hash(password)

        new_user = User(
            full_name=full_name,
            nida_number=nida,
            password_hash=hashed_password,
            role=role
        )

        db.session.add(new_user)
        db.session.commit()

        return jsonify({'message': 'User created successfully', 'user_id': new_user.id}), 201
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Registration failed: {str(e)}'}), 500


@auth_bp.route('/auth/login', methods=['POST'])
def login():
    data = request.get_json()

    nida = data.get('nida_number')
    password = data.get('password')

    if not nida or not password:
        return jsonify({'error': 'NIDA and password are required'}), 400
    
    user = User.query.filter_by(nida_number=nida).first()
    
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({'error': 'Invalid credentials'}), 401
    
    if not user.is_active:
        return jsonify({'error': 'Your account has been deactivated'}), 403
    
    session['user_id'] = user.id
    session['role'] = user.role
    session['full_name'] = user.full_name
    
    return jsonify({
        'message': 'Login successful', 
        'user_id': user.id, 
        'role': user.role,
        'full_name': user.full_name
    }), 200


@auth_bp.route('/auth/logout', methods=['POST'])
def logout():
    """Logout user and clear session"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 400
    
    session.clear()
    return jsonify({'message': 'Logged out successfully'}), 200


@auth_bp.route('/auth/user-info', methods=['GET'])
def get_user_info():
    """Get current logged-in user info"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    user = User.query.get(session['user_id'])
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify({
        'id': user.id,
        'full_name': user.full_name,
        'role': user.role,
        'nida_number': user.nida_number
    }), 200