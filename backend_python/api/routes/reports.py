"""Enhanced Reports — the smart newspaper editor with a filing system."""
from flask import Blueprint, request, jsonify, send_file, g
from api.routes.auth import token_required
from database.models import SensorLog, MLPrediction, Report
from database.connection import db
from reports.generator import ReportGenerator
from datetime import datetime
import os

reports_bp = Blueprint('reports', __name__)

# Simple cache: report_type + date_range -> (timestamp, result)
_report_cache = {}
_cache_ttl_seconds = 30


def _parse_date(date_str):
    """Safely turn a string into a datetime, or None."""
    if not date_str:
        return None
    for fmt in ('%Y-%m-%d', '%Y-%m-%dT%H:%M:%S', '%d/%m/%Y'):
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return None


@reports_bp.route('/sensor-logs', methods=['GET'])
@token_required
def get_sensor_logs():
    """Paginated sensor logs with optional filtering."""
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 50, type=int), 200)  # Cap at 200
    sensor_type = request.args.get('sensor_type')
    start = _parse_date(request.args.get('start_date'))
    end = _parse_date(request.args.get('end_date'))

    query = SensorLog.query
    if sensor_type:
        query = query.filter_by(sensor_type=sensor_type)
    if start:
        query = query.filter(SensorLog.timestamp >= start)
    if end:
        query = query.filter(SensorLog.timestamp <= end)

    logs = query.order_by(SensorLog.timestamp.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify({
        'logs': [log.to_dict() for log in logs.items],
        'total': logs.total,
        'pages': logs.pages,
        'current_page': page,
        'per_page': per_page
    })


@reports_bp.route('/ml-predictions', methods=['GET'])
@token_required
def get_ml_predictions():
    """Paginated ML prediction history."""
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 50, type=int), 200)
    model_type = request.args.get('model_type')

    query = MLPrediction.query
    if model_type:
        query = query.filter_by(model_type=model_type)

    predictions = query.order_by(MLPrediction.timestamp.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify({
        'predictions': [p.to_dict() for p in predictions.items],
        'total': predictions.total,
        'pages': predictions.pages,
        'current_page': page
    })


@reports_bp.route('/generate', methods=['POST'])
@token_required
def generate_report():
    """Generate a report and record who asked for it."""
    data = request.get_json() or {}
    report_type = data.get('type', 'summary')
    start_date = _parse_date(data.get('start_date'))
    end_date = _parse_date(data.get('end_date'))
    output_format = data.get('format', 'pdf').lower()

    # Cache key
    cache_key = f"{report_type}:{start_date}:{end_date}:{output_format}"
    now = datetime.utcnow().timestamp()
    if cache_key in _report_cache:
        cached_time, cached_path = _report_cache[cache_key]
        if now - cached_time < _cache_ttl_seconds and os.path.exists(cached_path):
            return send_file(cached_path, as_attachment=True,
                           download_name=f'report_{report_type}.{output_format}')

    generator = ReportGenerator()
    report_path = generator.generate(report_type, start_date, end_date, output_format)

    if report_path and os.path.exists(report_path):
        # Record in DB who generated this
        record = Report(
            report_type=report_type,
            file_path=report_path,
            parameters=str(data),
            generated_by=g.current_user_id
        )
        db.session.add(record)
        db.session.commit()
        
        # Cache it
        _report_cache[cache_key] = (now, report_path)
        
        return send_file(report_path, as_attachment=True,
                         download_name=f'report_{report_type}.{output_format}')
    else:
        return jsonify({'error': 'Failed to generate report'}), 500


@reports_bp.route('/stats', methods=['GET'])
@token_required
def get_stats():
    """Fast summary statistics using SQL aggregation (not Python loops)."""
    # Total counts
    total_logs = db.session.query(db.func.count(SensorLog.id)).scalar()
    total_predictions = db.session.query(db.func.count(MLPrediction.id)).scalar()

    # Average speed from last 100 readings — done in SQL, not Python
    avg_speed = db.session.query(db.func.avg(SensorLog.value))\
        .filter(SensorLog.sensor_type == 'speed')\
        .order_by(SensorLog.timestamp.desc())\
        .limit(100)\
        .scalar()
    
    # If no speed logs, avoid None
    avg_speed = round(float(avg_speed), 2) if avg_speed else 0.0

    # Recent prediction confidence
    avg_confidence = db.session.query(db.func.avg(MLPrediction.confidence))\
        .filter(MLPrediction.confidence.isnot(None))\
        .scalar()
    avg_confidence = round(float(avg_confidence), 3) if avg_confidence else 0.0

    return jsonify({
        'total_sensor_logs': total_logs,
        'total_ml_predictions': total_predictions,
        'average_speed_recent': avg_speed,
        'average_confidence_recent': avg_confidence,
        'system_status': 'operational',
        'timestamp': datetime.utcnow().isoformat()
    })