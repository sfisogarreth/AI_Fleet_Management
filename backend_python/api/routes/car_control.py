"""Car control routes - send commands to the vehicle."""
from flask import Blueprint, request, jsonify
from api.routes.auth import token_required
import serial
import config
import threading

car_control_bp = Blueprint('car_control', __name__)

# Serial connection (singleton)
_serial_conn = None
_lock = threading.Lock()


def get_serial_connection():
    """Get or create serial connection to the car."""
    global _serial_conn
    with _lock:
        if _serial_conn is None or not _serial_conn.is_open:
            try:
                _serial_conn = serial.Serial(
                    port=config.SERIAL_PORT,
                    baudrate=config.SERIAL_BAUDRATE,
                    timeout=config.SERIAL_TIMEOUT
                )
            except serial.SerialException as e:
                return None
        return _serial_conn


@car_control_bp.route('/move', methods=['POST'])
@token_required
def move():
    """Send movement command to the car."""
    data = request.get_json()
    speed = data.get('speed', 0)
    steering = data.get('steering', 0)

    speed = max(-config.MAX_SPEED, min(config.MAX_SPEED, speed))
    steering = max(-config.TURN_ANGLE_MAX, min(config.TURN_ANGLE_MAX, steering))

    conn = get_serial_connection()
    if conn:
        command = f"M:{speed}:{steering}\n"
        conn.write(command.encode())
        return jsonify({'status': 'sent', 'speed': speed, 'steering': steering})
    else:
        return jsonify({'status': 'simulated', 'speed': speed, 'steering': steering,
                        'warning': 'No serial connection'})


@car_control_bp.route('/stop', methods=['POST'])
@token_required
def stop():
    """Emergency stop command."""
    conn = get_serial_connection()
    if conn:
        conn.write(b"STOP\n")
    return jsonify({'status': 'stopped', 'message': 'Emergency stop executed'})


@car_control_bp.route('/mode', methods=['POST'])
@token_required
def set_mode():
    """Set driving mode: manual, auto, or assist."""
    data = request.get_json()
    mode = data.get('mode', 'manual')
    valid_modes = ['manual', 'auto', 'assist']

    if mode not in valid_modes:
        return jsonify({'error': f'Invalid mode. Choose from {valid_modes}'}), 400

    conn = get_serial_connection()
    if conn:
        conn.write(f"MODE:{mode}\n".encode())

    return jsonify({'mode': mode, 'status': 'set'})


@car_control_bp.route('/status', methods=['GET'])
@token_required
def get_status():
    """Get current car status."""
    conn = get_serial_connection()
    if conn:
        conn.write(b"STATUS\n")
        response = conn.readline().decode().strip()
        return jsonify({'raw_status': response})
    return jsonify({'status': 'unknown', 'mode': 'manual', 'speed': 0, 'steering': 0})
