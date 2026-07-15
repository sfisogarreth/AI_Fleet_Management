"""Sensor data ingestion and retrieval routes."""
from flask import Blueprint, request, jsonify
from api.routes.auth import token_required
from database.models import SensorLog
from database.connection import get_db
import json
from datetime import datetime

sensor_data_bp = Blueprint('sensor_data', __name__)


@sensor_data_bp.route('/ingest', methods=['POST'])
def ingest():
    """Ingest sensor data from the car (no auth required for hardware)."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    db = get_db()
    logs = []

    for reading in data.get('readings', []):
        log = SensorLog(
            sensor_type=reading.get('type'),
            value=reading.get('value'),
            unit=reading.get('unit', ''),
            raw_data=json.dumps(reading.get('raw', {})),
            timestamp=datetime.utcnow()
        )
        db.session.add(log)
        logs.append(log)

    db.session.commit()
    return jsonify({'ingested': len(logs), 'status': 'success'}), 201


@sensor_data_bp.route('/latest', methods=['GET'])
@token_required
def get_latest():
    """Get latest sensor readings."""
    sensor_type = request.args.get('type')
    limit = request.args.get('limit', 10, type=int)

    query = SensorLog.query
    if sensor_type:
        query = query.filter_by(sensor_type=sensor_type)

    logs = query.order_by(SensorLog.timestamp.desc()).limit(limit).all()
    return jsonify([log.to_dict() for log in logs])


@sensor_data_bp.route('/types', methods=['GET'])
@token_required
def get_sensor_types():
    """Get all available sensor types."""
    types = db.session.query(SensorLog.sensor_type).distinct().all()
    return jsonify([t[0] for t in types])


@sensor_data_bp.route('/stream', methods=['GET'])
@token_required
def stream_status():
    """Get real-time stream status."""
    return jsonify({
        'streaming': True,
        'websocket_url': f'ws://{request.host.split(":")[0]}:8765',
        'active_sensors': ['ultrasonic', 'camera', 'imu', 'speed']
    })
