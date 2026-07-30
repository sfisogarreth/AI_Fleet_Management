"""
MAZI VisionPilot — Bluetooth-to-WebSocket Bridge
Run this SEPARATELY from Flask:  python bridge/bt_bridge.py
"""
import asyncio
import json
import time
import serial
import serial.tools.list_ports
import websockets
from threading import Thread, Lock

WS_PORT = 8765

def find_bt_port():
    """Auto-detect ESP32 Bluetooth serial port"""
    ports = serial.tools.list_ports.comports()
    for p in ports:
        if any(x in p.description for x in ["AI-SelfDrivingCar", "MAZI", "Bluetooth", "HC-05", "HC-06"]):
            return p.device
    # Linux fallback after pairing:  sudo rfcomm bind 0 XX:XX:XX:XX:XX:XX
    return "/dev/rfcomm0"

class BTWebSocketBridge:
    def __init__(self):
        self.bt_port = find_bt_port()
        self.bt = None
        self.clients = set()
        self.telemetry = {
            "speed": 0.0, "steering": 0.0, "battery": 100.0,
            "temperature": 25.0, "obstacle_distance_cm": 200.0,
            "x": 0.0, "y": 0.0, "distance": 0.0, "mode": "manual"
        }
        self.lock = Lock()
        self.running = True
        self.loop = None

    def bt_reader(self):
        """Background thread: read ESP32 Bluetooth → update state"""
        try:
            self.bt = serial.Serial(self.bt_port, 115200, timeout=1)
            print(f"[BT] Connected to {self.bt_port}")
            buffer = ""
            while self.running:
                if self.bt.in_waiting:
                    data = self.bt.read(self.bt.in_waiting).decode('utf-8', errors='ignore')
                    buffer += data
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            msg = json.loads(line)
                            if msg.get("type") == "telemetry":
                                with self.lock:
                                    self.telemetry.update(msg.get("data", {}))
                                    # Simulate X/Y for map if not present
                                    if "x" not in self.telemetry:
                                        d = self.telemetry.get("distance", 0)
                                        self.telemetry["x"] = d
                                        self.telemetry["y"] = 0.0
                            # Forward raw JSON to all WS clients
                            if self.loop and self.clients:
                                asyncio.run_coroutine_threadsafe(
                                    self.broadcast(line), self.loop
                                )
                        except json.JSONDecodeError:
                            print(f"[BT RAW] {line}")
                time.sleep(0.001)
        except Exception as e:
            print(f"[BT ERROR] {e}")

    async def ws_handler(self, websocket, path):
        """Handle dashboard WebSocket connections"""
        self.clients.add(websocket)
        print(f"[WS] Client connected ({len(self.clients)} total)")
        try:
            async for message in websocket:
                # Forward commands from dashboard → ESP32 via Bluetooth
                if self.bt and self.bt.is_open:
                    self.bt.write((message + '\n').encode())
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.clients.discard(websocket)

    async def broadcast(self, message):
        if not self.clients:
            return
        dead = set()
        for client in self.clients:
            try:
                await client.send(message)
            except:
                dead.add(client)
        self.clients -= dead

    async def telemetry_loop(self):
        """Broadcast merged telemetry at 10Hz"""
        while self.running:
            with self.lock:
                packet = json.dumps({
                    "type": "telemetry",
                    "data": self.telemetry
                })
            await self.broadcast(packet)
            await asyncio.sleep(0.1)

    def run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        Thread(target=self.bt_reader, daemon=True).start()
        start_server = websockets.serve(self.ws_handler, "0.0.0.0", WS_PORT)
        self.loop.run_until_complete(start_server)
        self.loop.run_until_complete(self.telemetry_loop())

if __name__ == "__main__":
    print("=" * 50)
    print("MAZI VisionPilot — BT/WebSocket Bridge")
    print("=" * 50)
    print("1. Pair ESP32 Bluetooth to this computer first")
    print("2. Ensure /dev/rfcomm0 exists (Linux) or COM port (Windows)")
    print("3. Then open your dashboard at http://localhost:5000")
    print("=" * 50)
    BTWebSocketBridge().run()