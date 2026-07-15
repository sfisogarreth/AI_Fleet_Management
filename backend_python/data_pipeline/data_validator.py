"""Data validation utilities for sensor inputs."""
import numpy as np


class DataValidator:
    """Validates incoming sensor data for anomalies."""

    RANGES = {
        'ultrasonic': (0.0, 400.0),      # cm
        'speed': (0.0, 100.0),            # arbitrary units
        'steering': (-45.0, 45.0),        # degrees
        'temperature': (-40.0, 85.0),     # celsius
        'acceleration': (-20.0, 20.0),    # m/s^2
        'gyroscope': (-250.0, 250.0),     # degrees/s
        'battery': (0.0, 100.0),          # percentage
    }

    @classmethod
    def validate(cls, sensor_type, value):
        """Validate a single sensor reading."""
        if sensor_type not in cls.RANGES:
            return {'valid': True, 'warning': 'Unknown sensor type'}

        min_val, max_val = cls.RANGES[sensor_type]
        if value < min_val or value > max_val:
            return {
                'valid': False,
                'error': f'Value {value} out of range [{min_val}, {max_val}]',
                'sensor_type': sensor_type
            }

        return {'valid': True}

    @classmethod
    def validate_batch(cls, readings):
        """Validate a batch of sensor readings."""
        results = []
        for reading in readings:
            result = cls.validate(reading.get('type'), reading.get('value'))
            result['reading'] = reading
            results.append(result)
        return results

    @classmethod
    def detect_anomaly(cls, history, current_value, threshold=3.0):
        """Detect anomalies using Z-score."""
        if len(history) < 10:
            return {'anomaly': False, 'reason': 'Insufficient history'}

        mean = np.mean(history)
        std = np.std(history)
        if std == 0:
            return {'anomaly': False, 'reason': 'No variance'}

        z_score = abs((current_value - mean) / std)
        if z_score > threshold:
            return {
                'anomaly': True,
                'z_score': float(z_score),
                'threshold': threshold,
                'mean': float(mean),
                'std': float(std)
            }
        return {'anomaly': False, 'z_score': float(z_score)}


if __name__ == '__main__':
    print(DataValidator.validate('ultrasonic', 50.0))
    print(DataValidator.validate('speed', 150.0))
