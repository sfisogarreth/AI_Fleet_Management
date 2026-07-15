"""Serial port reader for hardware communication."""
import serial
import threading
import json
import time
import config


class SerialReader:
    """Reads sensor data from the car via serial port."""

    def __init__(self, port=None, baudrate=None):
        self.port = port or config.SERIAL_PORT
        self.baudrate = baudrate or config.SERIAL_BAUDRATE
        self.serial_conn = None
        self.running = False
        self.thread = None
        self.callbacks = []

    def connect(self):
        """Establish serial connection."""
        try:
            self.serial_conn = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=config.SERIAL_TIMEOUT
            )
            print(f"Connected to serial port {self.port} at {self.baudrate} baud")
            return True
        except serial.SerialException as e:
            print(f"Failed to connect to serial port: {e}")
            return False

    def disconnect(self):
        """Close serial connection."""
        self.running = False
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()
            print("Serial connection closed.")

    def register_callback(self, callback):
        """Register a callback function for incoming data."""
        self.callbacks.append(callback)

    def _read_loop(self):
        """Background thread to read serial data."""
        while self.running and self.serial_conn and self.serial_conn.is_open:
            try:
                line = self.serial_conn.readline().decode('utf-8').strip()
                if line:
                    self._process_line(line)
            except Exception as e:
                print(f"Serial read error: {e}")
                time.sleep(0.1)

    def _process_line(self, line):
        """Process a line of serial data."""
        try:
            # Expected format: {"type": "ultrasonic", "value": 45.2, "unit": "cm"}
            data = json.loads(line)
            for callback in self.callbacks:
                callback(data)
        except json.JSONDecodeError:
            # Handle plain text format
            parts = line.split(':')
            if len(parts) >= 2:
                data = {
                    'type': parts[0],
                    'value': float(parts[1]),
                    'unit': parts[2] if len(parts) > 2 else ''
                }
                for callback in self.callbacks:
                    callback(data)

    def start(self):
        """Start reading in background thread."""
        if not self.serial_conn or not self.serial_conn.is_open:
            if not self.connect():
                return False
        self.running = True
        self.thread = threading.Thread(target=self._read_loop, daemon=True)
        self.thread.start()
        return True

    def send_command(self, command):
        """Send a command to the car."""
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.write(f"{command}\n".encode())
            return True
        return False


if __name__ == '__main__':
    reader = SerialReader()
    reader.register_callback(lambda d: print(f"Received: {d}"))
    reader.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        reader.disconnect()
