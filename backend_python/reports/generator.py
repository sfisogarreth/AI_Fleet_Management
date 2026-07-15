"""Report generator for self-driving car analytics."""
import os
import json
from datetime import datetime, timedelta
from database.models import SensorLog, MLPrediction
from database.connection import get_db
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


class ReportGenerator:
    """Generates PDF/HTML reports from sensor and ML data."""

    def __init__(self, output_dir='../../ml_training/reports'):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def generate(self, report_type='summary', start_date=None, end_date=None):
        """Generate a report of the specified type."""
        if start_date is None:
            start_date = datetime.utcnow() - timedelta(days=7)
        if end_date is None:
            end_date = datetime.utcnow()

        if report_type == 'summary':
            return self._generate_summary(start_date, end_date)
        elif report_type == 'sensor':
            return self._generate_sensor_report(start_date, end_date)
        elif report_type == 'ml':
            return self._generate_ml_report(start_date, end_date)
        else:
            return self._generate_summary(start_date, end_date)

    def _generate_summary(self, start_date, end_date):
        """Generate a summary report."""
        logs = SensorLog.query.filter(
            SensorLog.timestamp.between(start_date, end_date)
        ).all()

        predictions = MLPrediction.query.filter(
            MLPrediction.timestamp.between(start_date, end_date)
        ).all()

        summary = {
            'generated_at': datetime.utcnow().isoformat(),
            'period': {'start': start_date.isoformat(), 'end': end_date.isoformat()},
            'total_sensor_logs': len(logs),
            'total_predictions': len(predictions),
            'sensor_types': list(set(l.sensor_type for l in logs)),
            'model_types': list(set(p.model_type for p in predictions)),
        }

        # Save JSON report
        report_path = os.path.join(self.output_dir, f'summary_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.json')
        with open(report_path, 'w') as f:
            json.dump(summary, f, indent=2)

        return report_path

    def _generate_sensor_report(self, start_date, end_date):
        """Generate sensor data visualization report."""
        logs = SensorLog.query.filter(
            SensorLog.timestamp.between(start_date, end_date)
        ).all()

        if len(logs) == 0:
            return None

        # Group by sensor type
        by_type = {}
        for log in logs:
            if log.sensor_type not in by_type:
                by_type[log.sensor_type] = []
            by_type[log.sensor_type].append(log.value)

        # Create plots
        fig, axes = plt.subplots(len(by_type), 1, figsize=(10, 3 * len(by_type)))
        if len(by_type) == 1:
            axes = [axes]

        for idx, (stype, values) in enumerate(by_type.items()):
            axes[idx].plot(values)
            axes[idx].set_title(f'{stype.capitalize()} Sensor Data')
            axes[idx].set_xlabel('Reading #')
            axes[idx].set_ylabel('Value')

        plt.tight_layout()
        report_path = os.path.join(self.output_dir, f'sensors_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.png')
        plt.savefig(report_path)
        plt.close()

        return report_path

    def _generate_ml_report(self, start_date, end_date):
        """Generate ML performance report."""
        predictions = MLPrediction.query.filter(
            MLPrediction.timestamp.between(start_date, end_date)
        ).all()

        if len(predictions) == 0:
            return None

        confidences = [p.confidence for p in predictions if p.confidence is not None]
        times = [p.processing_time_ms for p in predictions if p.processing_time_ms is not None]

        fig, axes = plt.subplots(1, 2, figsize=(12, 5))

        if confidences:
            axes[0].hist(confidences, bins=20, edgecolor='black')
            axes[0].set_title('Prediction Confidence Distribution')
            axes[0].set_xlabel('Confidence')
            axes[0].set_ylabel('Count')

        if times:
            axes[1].plot(times)
            axes[1].set_title('Processing Time Over Time')
            axes[1].set_xlabel('Prediction #')
            axes[1].set_ylabel('Time (ms)')

        plt.tight_layout()
        report_path = os.path.join(self.output_dir, f'ml_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.png')
        plt.savefig(report_path)
        plt.close()

        return report_path


if __name__ == '__main__':
    gen = ReportGenerator()
    print("ReportGenerator initialized.")
