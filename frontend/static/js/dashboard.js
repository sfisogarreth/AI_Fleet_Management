/* Dashboard controller for self-driving car UI */
class Dashboard {
    constructor() {
        this.apiBase = '/api';
        this.token = localStorage.getItem('token') || '';
        this.ws = window.carWS;
        this.sensorHistory = {};
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.connectWebSocket();
        this.startPolling();
        this.updateClock();
        setInterval(() => this.updateClock(), 1000);
    }

    setupEventListeners() {
        // Mode selector
        document.querySelectorAll('.mode-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                document.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                this.setMode(e.target.dataset.mode);
            });
        });

        // Emergency stop
        document.getElementById('emergency-stop')?.addEventListener('click', () => {
            this.emergencyStop();
        });

        // Speed slider
        document.getElementById('speed-slider')?.addEventListener('input', (e) => {
            document.getElementById('speed-value').textContent = e.target.value;
        });

        // Steering slider
        document.getElementById('steering-slider')?.addEventListener('input', (e) => {
            const angle = e.target.value;
            document.getElementById('steering-value').textContent = angle + '°';
            document.getElementById('steering-wheel').style.transform = `rotate(${angle}deg)`;
        });
    }

    connectWebSocket() {
        this.ws.on('connected', () => {
            this.log('WebSocket connected', 'info');
            this.updateConnectionStatus(true);
        });

        this.ws.on('disconnected', () => {
            this.log('WebSocket disconnected', 'warn');
            this.updateConnectionStatus(false);
        });

        this.ws.on('ultrasonic', (data) => {
            this.updateSensor('ultrasonic', data.value, data.unit);
        });

        this.ws.on('speed', (data) => {
            this.updateSensor('speed', data.value, data.unit);
            this.updateSpeedGauge(data.value);
        });

        this.ws.on('camera', (data) => {
            this.updateCameraFeed(data.image);
        });

        this.ws.on('ml_prediction', (data) => {
            this.updateMLPrediction(data);
        });

        this.ws.connect();
    }

    async apiRequest(endpoint, method = 'GET', body = null) {
        const options = {
            method,
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${this.token}`
            }
        };
        if (body) options.body = JSON.stringify(body);

        try {
            const response = await fetch(`${this.apiBase}${endpoint}`, options);
            if (response.status === 401) {
                window.location.href = '/login';
                return null;
            }
            return await response.json();
        } catch (e) {
            console.error('API request failed:', e);
            return null;
        }
    }

    async setMode(mode) {
        const result = await this.apiRequest('/car/mode', 'POST', { mode });
        if (result) {
            this.log(`Mode changed to: ${mode}`, 'info');
        }
    }

    async emergencyStop() {
        const result = await this.apiRequest('/car/stop', 'POST');
        this.log('EMERGENCY STOP activated!', 'error');
        document.getElementById('speed-slider').value = 0;
        document.getElementById('speed-value').textContent = '0';
    }

    async sendControl(speed, steering) {
        await this.apiRequest('/car/move', 'POST', { speed, steering });
    }

    updateSensor(name, value, unit = '') {
        const el = document.getElementById(`sensor-${name}`);
        if (el) {
            el.querySelector('.sensor-value').textContent = value.toFixed(1);
            el.querySelector('.sensor-unit').textContent = unit;
        }

        // Store history
        if (!this.sensorHistory[name]) this.sensorHistory[name] = [];
        this.sensorHistory[name].push({ value, time: Date.now() });
        if (this.sensorHistory[name].length > 100) {
            this.sensorHistory[name].shift();
        }
    }

    updateSpeedGauge(speed) {
        const gauge = document.getElementById('speed-gauge');
        if (gauge) {
            const maxSpeed = 100;
            const percentage = Math.min(speed / maxSpeed, 1);
            const circumference = 2 * Math.PI * 45;
            const offset = circumference - (percentage * circumference);
            gauge.querySelector('circle.progress').style.strokeDashoffset = offset;
            gauge.querySelector('.speed-value').textContent = Math.round(speed);
        }
    }

    updateCameraFeed(imageData) {
        const feed = document.getElementById('camera-feed');
        if (feed && imageData) {
            feed.innerHTML = `<img src="data:image/jpeg;base64,${imageData}" alt="Camera Feed">`;
        }
    }

    updateMLPrediction(data) {
        const container = document.getElementById('ml-predictions');
        if (!container) return;

        const card = document.createElement('div');
        card.className = 'ml-card';
        card.innerHTML = `
            <div class="ml-icon">${this.getModelIcon(data.model_type)}</div>
            <div class="ml-info">
                <div class="ml-name">${data.model_type}</div>
                <div class="ml-confidence">${data.prediction} (${(data.confidence * 100).toFixed(1)}%)</div>
            </div>
            <span class="ml-status badge ${data.confidence > 0.8 ? 'badge-success' : 'badge-warning'}">
                ${data.confidence > 0.8 ? 'High' : 'Low'}
            </span>
        `;
        container.insertBefore(card, container.firstChild);
        if (container.children.length > 5) {
            container.removeChild(container.lastChild);
        }
    }

    getModelIcon(type) {
        const icons = {
            'color': '🚦',
            'line': '🛣️',
            'obstacle': '🚧',
            'dqn': '🤖'
        };
        return icons[type] || '📊';
    }

    updateConnectionStatus(connected) {
        const status = document.getElementById('connection-status');
        if (status) {
            status.className = `badge ${connected ? 'badge-success' : 'badge-danger'}`;
            status.textContent = connected ? 'Connected' : 'Disconnected';
        }
    }

    log(message, level = 'info') {
        const console = document.getElementById('log-console');
        if (console) {
            const entry = document.createElement('div');
            entry.className = `log-entry ${level}`;
            const time = new Date().toLocaleTimeString();
            entry.textContent = `[${time}] ${message}`;
            console.insertBefore(entry, console.firstChild);
            if (console.children.length > 100) {
                console.removeChild(console.lastChild);
            }
        }
    }

    updateClock() {
        const el = document.getElementById('clock');
        if (el) {
            el.textContent = new Date().toLocaleTimeString();
        }
    }

    startPolling() {
        // Poll for latest sensor data every 2 seconds as fallback
        setInterval(async () => {
            if (!this.ws.connected) {
                const data = await this.apiRequest('/sensors/latest?limit=5');
                if (data) {
                    data.forEach(log => {
                        this.updateSensor(log.sensor_type, log.value, log.unit);
                    });
                }
            }
        }, 2000);
    }
}

// Initialize dashboard when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.dashboard = new Dashboard();
});
