"""Enhanced Database Writer — a smart librarian who files papers in batches."""
import time
import threading
from queue import Queue, Empty
from database.connection import get_db
from database.models import SensorLog, MLPrediction
from datetime import datetime


class DatabaseWriter:
    """
    A high-speed librarian that:
    1. Collects papers in a basket (queue)
    2. Files them in batches every 0.5 seconds
    3. Retries if the filing cabinet is stuck
    """

    # How many papers to collect before forcing a filing
    BATCH_SIZE = 50
    # How long to wait before filing a partial basket (seconds)
    FLUSH_INTERVAL = 0.5
    # Max retries if database is busy
    MAX_RETRIES = 3

    def __init__(self, auto_flush=True):
        self.db = get_db()
        # The "basket" where papers wait before filing
        self._sensor_queue = Queue()
        self._ml_queue = Queue()
        self._running = True
        self._lock = threading.Lock()

        # Start the background filing thread if requested
        if auto_flush:
            self._flush_thread = threading.Thread(target=self._background_flush, daemon=True)
            self._flush_thread.start()

    def write_sensor_log(self, sensor_type, value, unit='', raw_data=None, timestamp=None):
        """
        Drop a sensor reading into the basket.
        We DON'T file it immediately — we just toss it in the queue.
        """
        if timestamp is None:
            timestamp = datetime.utcnow()

        entry = {
            'sensor_type': sensor_type,
            'value': float(value),
            'unit': unit,
            'raw_data': str(raw_data) if raw_data else None,
            'timestamp': timestamp
        }
        self._sensor_queue.put(entry)

    def write_ml_prediction(self, model_type, prediction, confidence,
                            input_summary=None, processing_time_ms=None):
        """Drop an ML result into the ML basket."""
        entry = {
            'model_type': model_type,
            'prediction': str(prediction),
            'confidence': float(confidence) if confidence else 0.0,
            'input_summary': str(input_summary) if input_summary else None,
            'processing_time_ms': float(processing_time_ms) if processing_time_ms else None,
            'timestamp': datetime.utcnow()
        }
        self._ml_queue.put(entry)

    def write_batch(self, readings):
        """Toss a whole group of sensor readings into the basket at once."""
        for reading in readings:
            self.write_sensor_log(
                reading.get('type'),
                reading.get('value'),
                reading.get('unit', ''),
                reading.get('raw')
            )

    def _background_flush(self):
        """
        Background thread: every 0.5 seconds, grab everything from the baskets
        and file them all at once.
        """
        while self._running:
            time.sleep(self.FLUSH_INTERVAL)
            self._flush_sensor_queue()
            self._flush_ml_queue()

    def _flush_sensor_queue(self):
        """Grab all sensor papers from the basket and file them in one trip."""
        items = []
        # Grab everything currently in the queue (non-blocking)
        while True:
            try:
                items.append(self._sensor_queue.get_nowait())
            except Empty:
                break

        if not items:
            return

        # Try filing up to 3 times if the cabinet is stuck
        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                with self._lock:  # Only one person at the filing cabinet at a time
                    # bulk_insert_mappings = file many papers with ONE drawer open
                    self.db.session.bulk_insert_mappings(SensorLog, items)
                    self.db.session.commit()
                return  # Success!
            except Exception as e:
                self.db.session.rollback()  # Undo the messy attempt
                if attempt == self.MAX_RETRIES:
                    print(f"[DB Writer] FAILED after {attempt} retries: {e}")
                else:
                    time.sleep(0.1 * attempt)  # Wait longer each retry

    def _flush_ml_queue(self):
        """Same filing logic for ML predictions."""
        items = []
        while True:
            try:
                items.append(self._ml_queue.get_nowait())
            except Empty:
                break

        if not items:
            return

        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                with self._lock:
                    self.db.session.bulk_insert_mappings(MLPrediction, items)
                    self.db.session.commit()
                return
            except Exception as e:
                self.db.session.rollback()
                if attempt == self.MAX_RETRIES:
                    print(f"[DB Writer] ML FAILED after {attempt} retries: {e}")
                else:
                    time.sleep(0.1 * attempt)

    def flush_now(self):
        """Force an immediate filing (useful before shutdown)."""
        self._flush_sensor_queue()
        self._flush_ml_queue()

    def stop(self):
        """Close the library — file any remaining papers first."""
        self._running = False
        self.flush_now()
        if hasattr(self, '_flush_thread'):
            self._flush_thread.join(timeout=2.0)


if __name__ == '__main__':
    writer = DatabaseWriter()
    # Simulate 10 fast sensor readings
    for i in range(10):
        writer.write_sensor_log('speed', i * 0.5, 'm/s')
    print("10 readings queued. Background thread will file them shortly.")
    time.sleep(1)
    writer.stop()
    print("DatabaseWriter stopped cleanly.")