/**
 * Enhanced WebSocket connector for MAZI VisionPilot Digital Twin.
 * Features: heartbeat, offline message queue, jittered backoff, connection states.
 */
class TelemetryStreamer {
    static States = {
        CONNECTING: 'connecting',
        OPEN: 'open',
        CLOSING: 'closing',
        CLOSED: 'closed',
        RECONNECTING: 'reconnecting'
    };

    constructor(port = 8765, options = {}) {
        this.host = window.location.hostname;
        this.port = port;
        this.url = `ws://${this.host}:${this.port}`;
        this.options = {
            heartbeatInterval: 30000,
            heartbeatTimeout: 10000,
            maxReconnectDelay: 30000,
            messageBufferSize: 100,
            debug: false,
            ...options
        };

        this.socket = null;
        this.state = TelemetryStreamer.States.CLOSED;
        this.reconnectAttempts = 0;
        this.reconnectTimer = null;
        this.heartbeatTimer = null;
        this.heartbeatTimeoutTimer = null;
        this.messageQueue = [];
        this.stats = { messagesReceived: 0, bytesReceived: 0, connectedSince: null };
        
        this.statusIndicator = document.getElementById('ws-status');
        this._log('TelemetryStreamer initialized');
        this.connect();
    }

    _log(...args) {
        if (this.options.debug) console.log('[Telemetry]', ...args);
    }

    get stateText() {
        return {
            [TelemetryStreamer.States.CONNECTING]: 'Connecting...',
            [TelemetryStreamer.States.OPEN]: 'Twin Sync: LIVE',
            [TelemetryStreamer.States.CLOSING]: 'Closing...',
            [TelemetryStreamer.States.CLOSED]: 'Disconnected',
            [TelemetryStreamer.States.RECONNECTING]: 'Reconnecting...'
        }[this.state] || 'Unknown';
    }

    _updateUI() {
        if (!this.statusIndicator) return;
        const isLive = this.state === TelemetryStreamer.States.OPEN;
        this.statusIndicator.textContent = this.stateText;
        this.statusIndicator.className = `badge ${isLive ? 'badge-success pulse' : 'badge-danger'}`;
    }

    connect() {
        if (this.socket?.readyState === WebSocket.CONNECTING) return;
        
        this._cleanup();
        this.state = TelemetryStreamer.States.CONNECTING;
        this._updateUI();
        this._log(`Connecting to ${this.url}`);

        try {
            this.socket = new WebSocket(this.url);
            this.socket.binaryType = 'arraybuffer';

            this.socket.onopen = () => this._handleOpen();
            this.socket.onmessage = (event) => this._handleMessage(event);
            this.socket.onclose = (event) => this._handleClose(event);
            this.socket.onerror = (error) => this._handleError(error);
        } catch (err) {
            this._log('Connection error:', err);
            this._scheduleReconnect();
        }
    }

    _handleOpen() {
        this._log('Connection established');
        this.state = TelemetryStreamer.States.OPEN;
        this.reconnectAttempts = 0;
        this.stats.connectedSince = Date.now();
        this._updateUI();
        this._startHeartbeat();
        this._flushQueue();
    }

    _handleMessage(event) {
        this.stats.messagesReceived++;
        this.stats.bytesReceived += event.data.length || event.data.byteLength || 0;

        try {
            const telemetryData = JSON.parse(event.data);
            
            // Validate required fields
            if (!telemetryData || typeof telemetryData !== 'object') return;

            // Broadcast globally
            window.dispatchEvent(new CustomEvent('twin_telemetry', { 
                detail: telemetryData,
                timestamp: Date.now()
            }));

            // Also dispatch specific events for subsystems
            if (telemetryData.speed !== undefined) {
                window.dispatchEvent(new CustomEvent('twin_speed', { detail: telemetryData.speed }));
            }
        } catch (err) {
            this._log('Parse error:', err);
        }
    }

    _handleClose(event) {
        this._log(`Closed: code=${event.code}, reason=${event.reason || 'none'}, clean=${event.wasClean}`);
        this.state = TelemetryStreamer.States.CLOSED;
        this._updateUI();
        this._cleanup();
        
        // Don't reconnect on normal closure (code 1000, 1001)
        if (event.code !== 1000 && event.code !== 1001) {
            this._scheduleReconnect();
        }
    }

    _handleError(error) {
        console.error('[Telemetry] WebSocket error:', error);
        this.state = TelemetryStreamer.States.CLOSED;
        this._updateUI();
    }

    _startHeartbeat() {
        this.heartbeatTimer = setInterval(() => {
            if (this.socket?.readyState !== WebSocket.OPEN) return;
            
            this.socket.send(JSON.stringify({ type: 'ping', timestamp: Date.now() }));
            
            this.heartbeatTimeoutTimer = setTimeout(() => {
                this._log('Heartbeat timeout — forcing reconnect');
                this.socket?.close();
            }, this.options.heartbeatTimeout);
        }, this.options.heartbeatInterval);
    }

    _cleanup() {
        clearTimeout(this.reconnectTimer);
        clearInterval(this.heartbeatTimer);
        clearTimeout(this.heartbeatTimeoutTimer);
        this.heartbeatTimer = null;
        this.heartbeatTimeoutTimer = null;
    }

    _scheduleReconnect() {
        if (this.state === TelemetryStreamer.States.RECONNECTING) return;
        
        this.state = TelemetryStreamer.States.RECONNECTING;
        this._updateUI();

        // Jittered exponential backoff: delay = min(maxDelay, 2^attempts * 1000) + random(0-1000)
        const baseDelay = Math.min(1000 * (2 ** this.reconnectAttempts), this.options.maxReconnectDelay);
        const jitter = Math.floor(Math.random() * 1000);
        const delay = baseDelay + jitter;

        this._log(`Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts + 1})`);
        this.reconnectAttempts++;

        this.reconnectTimer = setTimeout(() => this.connect(), delay);
    }

    send(data) {
        const payload = typeof data === 'string' ? data : JSON.stringify(data);
        
        if (this.socket?.readyState === WebSocket.OPEN) {
            this.socket.send(payload);
            return true;
        } else {
            if (this.messageQueue.length < this.options.messageBufferSize) {
                this.messageQueue.push(payload);
            }
            return false;
        }
    }

    _flushQueue() {
        while (this.messageQueue.length > 0 && this.socket?.readyState === WebSocket.OPEN) {
            this.socket.send(this.messageQueue.shift());
        }
    }

    disconnect(code = 1000, reason = 'Client disconnect') {
        this._cleanup();
        this.reconnectAttempts = Infinity; // Prevent auto-reconnect
        this.socket?.close(code, reason);
    }

    getStats() {
        return {
            ...this.stats,
            state: this.state,
            reconnectAttempts: this.reconnectAttempts,
            queueLength: this.messageQueue.length,
            uptime: this.stats.connectedSince ? Date.now() - this.stats.connectedSince : 0
        };
    }
}

// Initialize with enhanced options
document.addEventListener('DOMContentLoaded', () => {
    window.twinStreamer = new TelemetryStreamer(8765, { debug: false });
});