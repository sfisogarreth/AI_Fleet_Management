"""Enhanced Report Generator — the professional printing press."""
import os
import json
from datetime import datetime, timedelta
from database.models import SensorLog, MLPrediction
from database.connection import db
import matplotlib
matplotlib.use('Agg')  # Headless mode (no GUI window)
import matplotlib.pyplot as plt
import numpy as np

# Try to import reportlab for real PDF generation
try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage
    from reportlab.lib.styles import getSampleStyleSheet
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


class ReportGenerator:
    """Generates PDF, PNG, and JSON reports from telemetry data."""

    def __init__(self, output_dir='../../ml_training/reports'):
        self.output_dir = os.path.abspath(output_dir)
        os.makedirs(self.output_dir, exist_ok=True)

    def generate(self, report_type='summary', start_date=None, end_date=None, output_format='pdf'):
        """Route to the correct generator based on type and format."""
        if start_date is None:
            start_date = datetime.utcnow() - timedelta(days=7)
        if end_date is None:
            end_date = datetime.utcnow()

        if report_type == 'summary':
            return self._generate_summary(start_date, end_date, output_format)
        elif report_type == 'sensor':
            return self._generate_sensor_report(start_date, end_date, output_format)
        elif report_type == 'ml':
            return self._generate_ml_report(start_date, end_date, output_format)
        else:
            return self._generate_summary(start_date, end_date, output_format)

    def _generate_summary(self, start_date, end_date, fmt):
        """Executive summary with key metrics."""
        # Use SQL COUNT instead of loading rows
        total_logs = db.session.query(db.func.count(SensorLog.id))\
            .filter(SensorLog.timestamp.between(start_date, end_date)).scalar()
            
        total_predictions = db.session.query(db.func.count(MLPrediction.id))\
            .filter(MLPrediction.timestamp.between(start_date, end_date)).scalar()

        # SQL aggregation for speed stats
        speed_stats = db.session.query(
            db.func.avg(SensorLog.value).label('avg'),
            db.func.min(SensorLog.value).label('min'),
            db.func.max(SensorLog.value).label('max')
        ).filter(
            SensorLog.sensor_type == 'speed',
            SensorLog.timestamp.between(start_date, end_date)
        ).first()

        summary = {
            'generated_at': datetime.utcnow().isoformat(),
            'period': {'start': start_date.isoformat(), 'end': end_date.isoformat()},
            'total_sensor_logs': int(total_logs or 0),
            'total_predictions': int(total_predictions or 0),
            'speed_summary': {
                'average': round(float(speed_stats.avg), 2) if speed_stats.avg else None,
                'min': round(float(speed_stats.min), 2) if speed_stats.min else None,
                'max': round(float(speed_stats.max), 2) if speed_stats.max else None,
            }
        }

        if fmt == 'json':
            path = self._save_path('summary', 'json')
            with open(path, 'w') as f:
                json.dump(summary, f, indent=2)
            return path
        
        # Default to PDF
        return self._render_pdf_summary(summary, 'summary')

    def _generate_sensor_report(self, start_date, end_date, fmt):
        """Sensor trend charts."""
        # Load ONLY the last 500 points for visualization (not millions)
        logs = SensorLog.query\
            .filter(SensorLog.timestamp.between(start_date, end_date))\
            .order_by(SensorLog.timestamp.desc())\
            .limit(500)\
            .all()

        if not logs:
            return None

        # Group by type
        by_type = {}
        for log in logs:
            by_type.setdefault(log.sensor_type, []).append((log.timestamp, log.value))

        fig, axes = plt.subplots(len(by_type), 1, figsize=(10, 3 * len(by_type)))
        if len(by_type) == 1:
            axes = [axes]

        for idx, (stype, points) in enumerate(sorted(by_type.items())):
            points = sorted(points, key=lambda x: x[0])  # Sort by time
            times = [p[0] for p in points]
            values = [p[1] for p in points]
            
            axes[idx].plot(times, values, linewidth=1.5)
            axes[idx].set_title(f'{stype.capitalize()} — Last {len(values)} readings')
            axes[idx].set_xlabel('Time')
            axes[idx].set_ylabel(log.unit if hasattr(log, 'unit') else 'Value')
            axes[idx].grid(True, alpha=0.3)

        plt.tight_layout()
        path = self._save_path('sensors', 'png')
        plt.savefig(path, dpi=150)
        plt.close(fig)  # CRITICAL: free memory
        return path

    def _generate_ml_report(self, start_date, end_date, fmt):
        """ML performance report."""
        predictions = MLPrediction.query\
            .filter(MLPrediction.timestamp.between(start_date, end_date))\
            .limit(1000)\
            .all()

        if not predictions:
            return None

        confidences = [p.confidence for p in predictions if p.confidence is not None]
        times = [p.processing_time_ms for p in predictions if p.processing_time_ms is not None]

        fig, axes = plt.subplots(1, 2, figsize=(12, 5))

        if confidences:
            axes[0].hist(confidences, bins=20, edgecolor='black', color='steelblue')
            axes[0].axvline(np.mean(confidences), color='red', linestyle='--', label=f'Mean: {np.mean(confidences):.2f}')
            axes[0].set_title('Prediction Confidence')
            axes[0].set_xlabel('Confidence')
            axes[0].set_ylabel('Count')
            axes[0].legend()

        if times:
            axes[1].plot(times, color='green', alpha=0.7)
            axes[1].axhline(np.mean(times), color='red', linestyle='--')
            axes[1].set_title('Processing Time')
            axes[1].set_xlabel('Prediction #')
            axes[1].set_ylabel('ms')

        plt.tight_layout()
        path = self._save_path('ml', 'png')
        plt.savefig(path, dpi=150)
        plt.close(fig)
        return path

    def _render_pdf_summary(self, data, prefix):
        """Generate a real PDF using reportlab if available, else fallback to"""