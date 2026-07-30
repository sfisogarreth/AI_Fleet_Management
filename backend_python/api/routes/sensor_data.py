"""Enhanced Sensor Data API"""
from flask import Blueprint, request, jsonify, current_app
from api.routes.auth import token_required
from database.models import SensorLog
from database.connection import db
from data_pipeline.database_writer import DatabaseWriter
import time
from datetime import datetime
from sqlalchemy import func

sensor_data_bp = Blueprint('sensor_data', __name__)
_db_writer = DatabaseWriter(auto_flush=True)


@sensor_data_bp.route('/ingest', methods=['POST'])
def ingest():
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'error': 'No data provided.'}), 400
    
    readings = data.get('readings', [])
    if not readings:
        return jsonify({'success': False, 'error': 'No readings provided.'}), 400
    
    if len(readings) > 500:
        return jsonify({'success': False, 'error': 'Too many readings. Max 500.'}), 413
    
    valid_logs = []
    for reading in readings:
        valid_logs.append({
            'type': reading.get('type'),
            'value': reading.get('value'),
            'unit': reading.get('unit', ''),
            'raw': reading.get('raw', {}),
            'timestamp': datetime.utcnow()
        })
    
    if valid_logs:
        _db_writer.write_batch(valid_logs)
    
    return jsonify({
        'success': True,
        'ingested': len(valid_logs)
    }), 201


@sensor_data_bp.route('/latest', methods=['GET'])
@token_required
def get_latest():
    sensor_type = request.args.get('type')
    limit = request.args.get('limit', 10, type=int)
    limit = min(max(limit, 1), 1000)
    
    query = SensorLog.query.order_by(SensorLog.timestamp.desc())
    if sensor_type:
        query = query.filter_by(sensor_type=sensor_type)
    
    logs = query.limit(limit).all()
    return jsonify({
        'success': True,
        'count': len(logs),
        'logs': [log.to_dict() for log in logs]
    })


@sensor_data_bp.route('/types', methods=['GET'])
@token_required
def get_sensor_types():
    types = db.session.query(SensorLog.sensor_type).distinct().all()
    return jsonify({
        'success': True,
        'sensor_types': [t[0] for t in types if t[0]]
    })


@sensor_data_bp.route('/stream', methods=['GET'])
@token_required
def stream_status():
    return jsonify({
        'success': True,
        'streaming': True,
        'websocket_url': 'ws://localhost:8765',
        'telemetry_rate_hz': 10,
        'active_sensors': ['ultrasonic', 'camera', 'imu', 'speed', 'steering', 'battery', 'temperature']
    })


@sensor_data_bp.route('/summary', methods=['GET'])
@token_required
def get_summary():
    one_hour_ago = datetime.utcnow() - __import__('datetime').timedelta(hours=1)
    
    stats = db.session.query(
        SensorLog.sensor_type,
        func.count(SensorLog.id).label('count'),
        func.avg(SensorLog.value).label('avg'),
        func.min(SensorLog.value).label('min'),
        func.max(SensorLog.value).label('max'),
        func.max(SensorLog.timestamp).label('last_seen')
    ).filter(SensorLog.timestamp >= one_hour_ago)\
     .group_by(SensorLog.sensor_type)\
     .all()
    
    return jsonify({
        'success': True,
        'period': 'last_hour',
        'sensors': {
            row.sensor_type: {
                'count': row.count,
                'avg': round(float(row.avg), 3) if row.avg else None,
                'min': round(float(row.min), 3) if row.min else None,
                'max': round(float(row.max), 3) if row.max else None,
                'last_seen': row.last_seen.isoformat() if row.last_seen else None
            }
            for row in stats
        }
    })