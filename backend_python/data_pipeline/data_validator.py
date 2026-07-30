"""Enhanced Data Validator — like a smart security guard with multiple checks."""
import numpy as np
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class SensorProfile:
    """A profile card for each sensor type."""
    min_val: float
    max_val: float
    unit: str
    max_change_per_sec: Optional[float] = None  # How fast can it change?


class DataValidator:
    """
    Smart validator with 3 layers of protection:
    1. Range Check (is the number physically possible?)
    2. Rate Check (did it jump too fast?)
    3. Statistical Check (is it behaving weird compared to history?)
    """

    # Sensor "profile cards" — easy to add new sensors without touching code
    PROFILES: Dict[str, SensorProfile] = {
        'ultrasonic':    SensorProfile(0.0, 400.0, 'cm', max_change_per_sec=50.0),
        'speed':         SensorProfile(0.0, 3.5, 'm/s', max_change_per_sec=2.0),
        'steering':      SensorProfile(-45.0, 45.0, 'deg', max_change_per_sec=20.0),
        'temperature':   SensorProfile(-40.0, 85.0, '°C', max_change_per_sec=5.0),
        'acceleration':  SensorProfile(-20.0, 20.0, 'm/s²', max_change_per_sec=10.0),
        'gyroscope':     SensorProfile(-250.0, 250.0, 'deg/s', max_change_per_sec=100.0),
        'battery':       SensorProfile(0.0, 100.0, '%', max_change_per_sec=1.0),
        'obstacle_cm':   SensorProfile(0.0, 500.0, 'cm', max_change_per_sec=100.0),
    }

    # Keep a short memory of recent values for each sensor (like a club guest list)
    _history: Dict[str, deque] = {}
    _last_seen: Dict[str, dict] = {}  # Remember last value + timestamp

    @classmethod
    def validate(cls, sensor_type: str, value: float, timestamp: Optional[float] = None):
        """
        Run all 3 security checks on one sensor reading.
        Returns a 'report card' with pass/fail details.
        """
        result = {
            'sensor_type': sensor_type,
            'value': value,
            'checks': {},
            'valid': True,
            'warnings': []
        }

        # --- CHECK 1: Do we know this sensor? ---
        profile = cls.PROFILES.get(sensor_type)
        if profile is None:
            result['checks']['known'] = {'passed': True, 'note': 'Unknown sensor, allowing'}
            return result  # Unknown sensors pass through but are flagged

        # --- CHECK 2: Range Check (is it physically possible?) ---
        in_range = profile.min_val <= value <= profile.max_val
        result['checks']['range'] = {
            'passed': in_range,
            'expected': f'{profile.min_val} to {profile.max_val} {profile.unit}'
        }
        if not in_range:
            result['valid'] = False
            result['warnings'].append(
                f'OUT OF RANGE: {value} {profile.unit} '
                f'(allowed: {profile.min_val}-{profile.max_val})'
            )
            return result  # Stop here — dangerous value

        # --- CHECK 3: Rate of Change (did it jump too fast?) ---
        if profile.max_change_per_sec is not None and timestamp is not None:
            last = cls._last_seen.get(sensor_type)
            if last is not None:
                time_diff = timestamp - last['timestamp']
                if time_diff > 0:
                    change = abs(value - last['value']) / time_diff
                    rate_ok = change <= profile.max_change_per_sec
                    result['checks']['rate'] = {
                        'passed': rate_ok,
                        'change_per_sec': round(change, 2),
                        'allowed': profile.max_change_per_sec
                    }
                    if not rate_ok:
                        result['valid'] = False
                        result['warnings'].append(
                            f'SPIKE DETECTED: changed {round(change, 2)} {profile.unit}/s '
                            f'(max allowed: {profile.max_change_per_sec})'
                        )
                        return result

            # Save this reading for next time
            cls._last_seen[sensor_type] = {'value': value, 'timestamp': timestamp}

        # --- CHECK 4: Statistical Anomaly (MAD — Median Absolute Deviation) ---
        # MAD is better than Z-Score because it ignores crazy outliers automatically
        hist = cls._history.setdefault(sensor_type, deque(maxlen=50))
        if len(hist) >= 10:
            median = np.median(hist)
            mad = np.median([abs(v - median) for v in hist])  # Median of deviations
            if mad == 0:
                mad = 0.001  # Prevent divide-by-zero

            # Modified Z-Score using MAD (robust to outliers)
            modified_z = 0.6745 * (value - median) / mad
            anomaly = abs(modified_z) > 3.5  # 3.5 is the standard threshold

            result['checks']['statistics'] = {
                'passed': not anomaly,
                'median': round(median, 2),
                'mad': round(mad, 2),
                'modified_z': round(modified_z, 2)
            }
            if anomaly:
                result['warnings'].append(
                    f'STATISTICAL ANOMALY: value {value} is unusual '
                    f'(median={median}, z={round(modified_z, 2)})'
                )
                # We WARN but don't reject — might be a real emergency stop

        # Add to history
        hist.append(value)
        return result

    @classmethod
    def validate_batch(cls, readings: List[dict]):
        """Check a whole group of sensors at once (like checking a group of friends)."""
        results = []
        for reading in readings:
            result = cls.validate(
                reading.get('type'),
                reading.get('value'),
                reading.get('timestamp', time.time())
            )
            result['reading'] = reading
            results.append(result)
        return results


# Import time here so it's available for the class methods
import time


if __name__ == '__main__':
    # Quick demo
    print("--- Normal Reading ---")
    print(DataValidator.validate('speed', 1.5, time.time()))

    print("\n--- Out of Range ---")
    print(DataValidator.validate('battery', 150.0, time.time()))

    print("\n--- Spike (too fast) ---")
    t = time.time()
    DataValidator.validate('temperature', 25.0, t)
    print(DataValidator.validate('temperature', 45.0, t + 0.1))  # 200°C/s jump!