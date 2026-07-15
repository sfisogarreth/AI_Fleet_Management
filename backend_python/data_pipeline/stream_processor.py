"""Real-time stream processor for sensor data."""
import asyncio
import json
import websockets
import threading
from collections import deque
import numpy as np
import config


class StreamProcessor:
    """Processes and broadcasts sensor data via WebSocket."""

    def __init__(self, host=None, port=None):
        self.host = host or config.WS_HOST
        self.port = port or config.WS_PORT
        self.clients = set()
        self.data_buffer = deque(maxlen=1000)
        self.running = False
        self.loop = None
        self.thread = None

    async def _handler(self, websocket, path):
        """Handle WebSocket connections."""
        self.clients.add(websocket)
        try:
            async for message in websocket:
                # Handle incoming commands from clients
                data = json.loads(message)
                if data.get('action') == 'get_history':
                    history = list(self.data_buffer)[-100:]
                    await websocket.send(json.dumps({'history': history}))
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.clients.discard(websocket)

    async def _broadcast(self, data):
        """Broadcast data to all connected clients."""
        if self.clients:
            message = json.dumps(data)
            disconnected = set()
            for client in self.clients:
                try:
                    await client.send(message)
                except websockets.exceptions.ConnectionClosed:
                    disconnected.add(client)
            self.clients -= disconnected

    def broadcast(self, data):
        """Synchronous wrapper to broadcast data."""
        self.data_buffer.append(data)
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self._broadcast(data), self.loop)

    def _run_server(self):
        """Run the WebSocket server."""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        start_server = websockets.serve(self._handler, self.host, self.port)
        self.loop.run_until_complete(start_server)
        print(f"WebSocket server started on ws://{self.host}:{self.port}")
        self.loop.run_forever()

    def start(self):
        """Start the WebSocket server in a background thread."""
        self.running = True
        self.thread = threading.Thread(target=self._run_server, daemon=True)
        self.thread.start()

    def stop(self):
        """Stop the WebSocket server."""
        self.running = False
        if self.loop:
            self.loop.call_soon_threadsafe(self.loop.stop)


if __name__ == '__main__':
    processor = StreamProcessor()
    processor.start()
    import time
    try:
        while True:
            processor.broadcast({
                'type': 'test',
                'value': np.random.random(),
                'timestamp': time.time()
            })
            time.sleep(1)
    except KeyboardInterrupt:
        processor.stop()
