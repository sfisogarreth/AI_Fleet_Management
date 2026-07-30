"""Enhanced Serial Bridge — a translator that speaks Hardware AND Simulation."""
import serial
import serial.tools.list_ports
import json
import time
import numpy as np
from queue import Queue
from ai_engine.reinforcement_learning.environment import DigitalTwinEnv


class SerialReader:
    """
    A smart translator with 3 jobs:
    1. Find and connect to hardware automatically
    2. If no hardware, run the Digital Twin simulation
    3. Handle messy serial data gracefully (half-messages, disconnects)
    """

    # Common Arduino/USB identifiers
    HARDWARE_SIGNATURES = ['Arduino', 'USB-SERIAL', 'CH340', 'CP2102', 'FTDI']

    def __init__(self, preferred_port=None, baudrate=115200):
        self.simulation_mode = False
        self.twin_env = None
        self.ser = None
        self.baudrate = baudrate

        # Message buffer for incomplete serial lines
        self._buffer = ""
        self._action_queue = Queue()  # AI can send steering commands here
        self._last_action = 4  # Default: straight, medium speed

        # Try to find hardware
        if preferred_port:
            success = self._try_connect(preferred_port)
        else:
            success = self._auto_connect()

        if not success:
            print("[SerialReader] No hardware found. Starting Digital Twin SIMULATION.")
            self.simulation_mode = True
            self.twin_env = DigitalTwinEnv()
            self.twin_env.reset()
            self._sim_timer = time.time()

    def _auto_connect(self):
        """Scan all USB ports and look for something that smells like an Arduino."""
        ports = list(serial.tools.list_ports.comports())
        for port in ports:
            desc = port.description.upper()
            if any(sig.upper() in desc for sig in self.HARDWARE_SIGNATURES):
                if self._try_connect(port.device):
                    return True
        return False

    def _try_connect(self, port_name):
        """Attempt a handshake with one specific port."""
        try:
            self.ser = serial.Serial(port_name, self.baudrate, timeout=1)
            # Wait for Arduino to boot (it resets on serial open)
            time.sleep(2.0)
            # Send a ping, expect a pong
            self.ser.write(b'{"cmd":"ping"}\n')
            time.sleep(0.1)
            response = self.ser.readline().decode('utf-8', errors='ignore').strip()
            if response:
                print(f"[SerialReader] Connected to hardware on {port_name}")
                return True
            self.ser.close()
        except Exception as e:
            print(f"[SerialReader] Could not open {port_name}: {e}")
        return False

    def send_command(self, action_idx):
        """
        The AI calls this to tell the car what to do.
        In hardware mode, it sends a JSON command.
        In simulation mode, it stores the action for next physics tick.
        """
        self._last_action = action_idx
        if not self.simulation_mode and self.ser and self.ser.is_open:
            try:
                cmd = json.dumps({'action': int(action_idx)}) + '\n'
                self.ser.write(cmd.encode())
            except Exception as e:
                print(f"[SerialReader] Write failed: {e}")
                self._attempt_reconnect()

    def _attempt_reconnect(self):
        """If the cable wiggles loose, try to find it again."""
        if self.ser:
            try:
                self.ser.close()
            except:
                pass
        print("[SerialReader] Attempting reconnect...")
        if not self._auto_connect():
            print("[SerialReader] Reconnect failed. Switching to SIMULATION fallback.")
            self.simulation_mode = True
            self.twin_env = DigitalTwinEnv()
            self.twin_env.reset()

    def read_data(self):
        """
        Read one complete data packet.
        Returns a JSON string, or None if nothing is ready.
        """
        if self.simulation_mode:
            return self._read_simulation()

        if not self.ser or not self.ser.is_open:
            self._attempt_reconnect()
            return None

        try:
            # Read whatever is in the serial pipe
            raw = self.ser.read(self.ser.in_waiting or 1)
            if raw:
                self._buffer += raw.decode('utf-8', errors='ignore')

            # Serial sends \n at end of messages. Split on \n.
            if '\n' in self._buffer:
                line, self._buffer = self._buffer.split('\n', 1)
                line = line.strip()
                if line:
                    return self._enrich_hardware_data(line)
        except serial.SerialException:
            self._attempt_reconnect()
        except Exception as e:
            print(f"[SerialReader] Read error: {e}")

        return None

    def _enrich_hardware_data(self, raw_line):
        """Add a timestamp and validation wrapper around raw hardware JSON."""
        try:
            data = json.loads(raw_line)
            data['_source'] = 'hardware'
            data['_timestamp'] = time.time()
            return json.dumps(data)
        except json.JSONDecodeError:
            # Sometimes Arduino sends garbage during boot — ignore it
            return None

    def _read_simulation(self):
        """Run the physics engine for one tick and return fake sensor data."""
        now = time.time()
        elapsed = now - self._sim_timer
        if elapsed < 0.1:
            time.sleep(0.1 - elapsed)  # Maintain 10Hz
        self._sim_timer = time.time()

        # Use the LAST action the AI requested (not hardcoded to 4)
        action = self._last_action
        _, _, done, telemetry = self.twin_env.step(action)

        if done:
            self.twin_env.reset()

        # Add realistic noise (sensors are never perfect)
        mock_data = {
            "_source": "simulation",
            "_timestamp": time.time(),
            "speed": round(self._add_noise(telemetry['speed'], 0.05), 2),
            "steering": round(self._add_noise(telemetry['steering'], 0.5), 2),
            "obstacle_distance_cm": round(self._add_noise(telemetry['obstacle_cm'], 3.0), 1),
            "cross_track_error": round(self._add_noise(telemetry['y'], 0.02), 3),
            "battery_level": round(telemetry['battery'], 1),
            "temperature": round(self._add_noise(telemetry['temperature'], 0.2), 1),
            "position_x": round(telemetry['x'], 2),
            "position_y": round(telemetry['y'], 2),
            "traffic_light": telemetry['traffic_light']
        }
        return json.dumps(mock_data)

    def _add_noise(self, value, std_dev):
        """Real sensors are wiggly. Add Gaussian noise to fake that."""
        return max(0.0, np.random.normal(value, std_dev))


if __name__ == "__main__":
    reader = SerialReader()  # Will auto-detect or simulate
    for _ in range(5):
        data = reader.read_data()
        if data:
            print(data)