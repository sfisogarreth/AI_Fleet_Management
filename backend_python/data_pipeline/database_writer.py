"""Database writer for persisting sensor data and predictions."""
from database.connection import get_db
from database.models import SensorLog, MLPrediction
from datetime import datetime


class DatabaseWriter:
    """Writes validated sensor data and ML predictions to the database."""

    def __init__(self):
        self.db = get_db()

    def write_sensor_log(self, sensor_type, value, unit='', raw_data=None):
        """Write a single sensor log entry."""
        log = SensorLog(
            sensor_type=sensor_type,
            value=value,
            unit=unit,
            raw_data=raw_data,
            timestamp=datetime.utcnow()
        )
        self.db.session.add(log)
        self.db.session.commit()
        return log.id

    def write_ml_prediction(self, model_type, prediction, confidence,
                            input_summary=None, processing_time_ms=None):
        """Write an ML prediction result."""
        pred = MLPrediction(
            model_type=model_type,
            prediction=str(prediction),
            confidence=confidence,
            input_summary=input_summary,
            processing_time_ms=processing_time_ms,
            timestamp=datetime.utcnow()
        )
        self.db.session.add(pred)
        self.db.session.commit()
        return pred.id

    def write_batch(self, readings):
        """Write multiple sensor readings in a batch."""
        logs = []
        for reading in readings:
            log = SensorLog(
                sensor_type=reading.get('type'),
                value=reading.get('value'),
                unit=reading.get('unit', ''),
                raw_data=str(reading.get('raw', {})),
                timestamp=datetime.utcnow()
            )
            self.db.session.add(log)
            logs.append(log)
        self.db.session.commit()
        return [log.id for log in logs]


if __name__ == '__main__':
    writer = DatabaseWriter()
    print("DatabaseWriter initialized.")
