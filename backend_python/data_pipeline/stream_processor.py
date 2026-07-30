"""Enhanced Stream Processor — a professional radio station with quality control."""
import json
import time
import threading
from queue import Queue, Full
from collections import deque
from data_pipeline.serial_reader import SerialReader


class StreamProcessor:
    """
    A live radio station that:
    1. Reads telemetry from the car (SerialReader)
    2. Broadcasts to all connected dashboard clients
    3. Drops old news if listeners are slow (backpressure)
    4. Keeps a recent history for new listeners
    """

    # How many old messages to keep for "catch-up" (last 10 seconds at 10Hz)
    HISTORY_SIZE = 100
    # Max queue size per client (if client is slow, drop old messages)
    CLIENT_QUEUE_MAX = 5

    def __init__(self, broadcast_rate_hz=10):
        self.vehicle_bridge = SerialReader()
        self.history = deque(maxlen=self.HISTORY_SIZE)
        self.clients = {}  # client_id -> Queue
        self._client_counter = 0
        self._lock = threading.Lock()
        self._running = False
        self._broadcast_interval = 1.0 / broadcast_rate_hz

        # Threads
        self._reader_thread = None
        self._broadcaster_thread = None

    def register_client(self):
        """
        A new dashboard opens. Give it a personal mailbox (Queue).
        Returns: (client_id, queue) — the queue is where we drop messages.
        """
        with self._lock:
            self._client_counter += 1
            cid = self._client_counter
            # Each client gets its own small queue. If full, old messages are dropped.
            q = Queue(maxsize=self.CLIENT_QUEUE_MAX)
            self.clients[cid] = q
        return cid, q

    def unregister_client(self, client_id):
        """A dashboard closed. Remove its mailbox."""
        with self._lock:
            self.clients.pop(client_id, None)

    def get_history(self, n=100):
        """Give a new client the last N messages so they see the recent past."""
        with self._lock:
            return list(self.history)[-n:]

    def start(self):
        """Turn on the radio station."""
        if self._running:
            return
        self._running = True

        # Thread 1: Reads from car at car's native speed
        self._reader_thread = threading.Thread(target=self._read_loop, daemon=True)
        self._reader_thread.start()

        # Thread 2: Broadcasts at steady 10Hz (no faster than dashboards can draw)
        self._broadcaster_thread = threading.Thread(target=self._broadcast_loop, daemon=True)
        self._broadcaster_thread.start()

        print("[StreamProcessor] Started. Broadcasting telemetry...")

    def stop(self):
        """Turn off the radio station gracefully."""
        self._running = False
        for t in [self._reader_thread, self._broadcaster_thread]:
            if t:
                t.join(timeout=2.0)
        print("[StreamProcessor] Stopped.")

    def _read_loop(self):
        """
        Background thread: constantly ask the car for data.
        Store it in history. Don't broadcast yet.
        """
        while self._running:
            try:
                raw = self.vehicle_bridge.read_data()
                if raw:
                    data = json.loads(raw)
                    with self._lock:
                        self.history.append(data)
            except Exception as e:
                print(f"[StreamProcessor] Read error: {e}")
            time.sleep(0.01)  # Small sleep to prevent CPU spinning

    def _broadcast_loop(self):
        """
        Background thread: every 100ms, grab the LATEST message
        and drop it in every client's mailbox.
        """
        while self._running:
            start = time.time()

            # Get the most recent telemetry (or None if nothing yet)
            with self._lock:
                latest = self.history[-1] if self.history else None

            if latest:
                msg = json.dumps(latest)
                dead_clients = []

                with self._lock:
                    for cid, q in self.clients.items():
                        try:
                            q.put_nowait(msg)  # Non-blocking
                        except Full:
                            # Client is too slow — old message was dropped. That's OK.
                            pass

            # Sleep exactly enough to maintain 10Hz
            elapsed = time.time() - start
            if elapsed < self._broadcast_interval:
                time.sleep(self._broadcast_interval - elapsed)


# Singleton accessor for the rest of the app
_stream_instance = None

def get_stream_processor():
    """Get the one-and-only radio station (lazy initialization)."""
    global _stream_instance
    if _stream_instance is None:
        _stream_instance = StreamProcessor()
    return _stream_instance


if __name__ == '__main__':
    proc = get_stream_processor()
    proc.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        proc.stop()