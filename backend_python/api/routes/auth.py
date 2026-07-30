"""Authentication API — using Flask-JWT-Extended."""
from flask import Blueprint, request, jsonify, current_app
from functools import wraps
import datetime
import re
from database.models import User
from database.connection import db
from config import get_config

from flask_jwt_extended import (
    create_access_token, jwt_required, get_jwt_identity,
    verify_jwt_in_request
)

auth_bp = Blueprint('auth', __name__)
_config = get_config()


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({'success': False, 'message': 'Authentication token is missing'}), 401
        
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            return jsonify({'success': False, 'message': 'Token malformed'}), 401
        
        try:
            verify_jwt_in_request()
        except Exception:
            return jsonify({'success': False, 'message': 'Token is invalid or expired.'}), 401
            
        return f(*args, **kwargs)
    return decorated


def _validate_password(password):
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter."
    if not re.search(r'\d', password):
        return False, "Password must contain at least one number."
    return True, None


@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = (data.get('username') or '').strip().lower()
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'success': False, 'message': 'Username and password are required.'}), 400
    
    if len(username) < 3:
        return jsonify({'success': False, 'message': 'Username must be at least 3 characters.'}), 400
    
    valid, msg = _validate_password(password)
    if not valid:
        return jsonify({'success': False, 'message': msg}), 400
    
    existing = User.query.filter_by(username=username).first()
    if existing:
        return jsonify({'success': False, 'message': 'Registration failed. Please try a different username.'}), 409
    
    try:
        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return jsonify({'success': True, 'message': 'User registered successfully.'}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'An error occurred. Please try again.'}), 500


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = (data.get('username') or '').strip().lower()
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'success': False, 'message': 'Invalid credentials.'}), 401
    
    user = User.query.filter_by(username=username).first()
    
    if not user or not user.check_password(password):
        return jsonify({'success': False, 'message': 'Invalid credentials.'}), 401
    
    token = create_access_token(
        identity=str(user.id),
        expires_delta=datetime.timedelta(seconds=_config.JWT_ACCESS_TOKEN_EXPIRES)
    )
    
    return jsonify({
        'success': True,
        'token': token,
        'user': {
            'id': user.id,
            'username': user.username,
            'is_admin': user.is_admin
        }
    })


@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def profile():
    user_id = get_jwt_identity()
    user = User.query.get(int(user_id))
    if not user:
        return jsonify({'success': False, 'message': 'User not found.'}), 404
    return jsonify({'success': True, 'user': user.to_dict()})


@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh_token():
    user_id = get_jwt_identity()
    user = User.query.get(int(user_id))
    if not user:
        return jsonify({'success': False, 'message': 'User not found.'}), 404
    new_token = create_access_token(identity=str(user_id))
    return jsonify({'success': True, 'token': new_token})