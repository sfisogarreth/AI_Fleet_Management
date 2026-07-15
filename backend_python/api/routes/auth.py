"""Authentication routes for the API."""
from flask import Blueprint, request, jsonify
from functools import wraps
import jwt
import datetime
from database.models import User
from database.connection import get_db
import config

auth_bp = Blueprint('auth', __name__)


def token_required(f):
    """Decorator to require JWT token for protected routes."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token:
            return jsonify({'message': 'Token is missing'}), 401
        try:
            token = token.split(' ')[1] if ' ' in token else token
            data = jwt.decode(token, config.SECRET_KEY, algorithms=['HS256'])
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Token is invalid'}), 401
        return f(*args, **kwargs)
    return decorated


@auth_bp.route('/register', methods=['POST'])
def register():
    """Register a new user."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'message': 'Username and password required'}), 400

    db = get_db()
    if User.query.filter_by(username=username).first():
        return jsonify({'message': 'Username already exists'}), 409

    user = User(username=username)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    return jsonify({'message': 'User registered successfully'}), 201


@auth_bp.route('/login', methods=['POST'])
def login():
    """Login and get JWT token."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        return jsonify({'message': 'Invalid credentials'}), 401

    token = jwt.encode(
        {'user_id': user.id, 'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)},
        config.SECRET_KEY,
        algorithm='HS256'
    )

    return jsonify({'token': token, 'user': {'id': user.id, 'username': user.username}})


@auth_bp.route('/profile', methods=['GET'])
@token_required
def profile():
    """Get current user profile."""
    token = request.headers.get('Authorization').split(' ')[1]
    data = jwt.decode(token, config.SECRET_KEY, algorithms=['HS256'])
    user = User.query.get(data['user_id'])
    return jsonify({'id': user.id, 'username': user.username, 'created_at': user.created_at.isoformat()})
