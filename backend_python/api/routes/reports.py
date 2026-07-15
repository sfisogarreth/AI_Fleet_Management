"""Report generation routes."""
from flask import Blueprint, request, jsonify, send_file
from api.routes.auth import token_required
from database.models import SensorLog, MLPrediction, Report
from database.connection import get_db
from reports.generator import ReportGenerator
import os

reports_bp = Blueprint('reports', __name__)


@reports_bp.route('/sensor-logs', methods=['GET'])
@token_required
def get_sensor_logs():
    """Get paginated sensor logs."""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    sensor_type = request.args.get('sensor_type')

    query = SensorLog.query
    if sensor_type:
        query = query.filter_by(sensor_type=sensor_type)

    logs = query.order_by(SensorLog.timestamp.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify({
        'logs': [log.to_dict() for log in logs.items],
        'total': logs.total,
        'pages': logs.pages,
        'current_page': page
    })


@reports_bp.route('/ml-predictions', methods=['GET'])
@token_required
def get_ml_predictions():
    """Get ML prediction history."""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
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
    """Generate a comprehensive report."""
    data = request.get_json()
    report_type = data.get('type', 'summary')
    start_date = data.get('start_date')
    end_date = data.get('end_date')

    generator = ReportGenerator()
    report_path = generator.generate(report_type, start_date, end_date)

    if report_path and os.path.exists(report_path):
        return send_file(report_path, as_attachment=True,
                         download_name=f'report_{report_type}.pdf')
    else:
        return jsonify({'error': 'Failed to generate report'}), 500


@reports_bp.route('/stats', methods=['GET'])
@token_required
def get_stats():
    """Get summary statistics."""
    db = get_db()
    total_logs = SensorLog.query.count()
    total_predictions = MLPrediction.query.count()

    # Recent averages
    recent_logs = SensorLog.query.order_by(SensorLog.timestamp.desc()).limit(100).all()
    avg_speed = sum(l.value for l in recent_logs if l.sensor_type == 'speed') / max(len([l for l in recent_logs if l.sensor_type == 'speed']), 1)

    return jsonify({
        'total_sensor_logs': total_logs,
        'total_ml_predictions': total_predictions,
        'average_speed_recent': round(avg_speed, 2),
        'system_status': 'operational'
    })
