/* Data visualization charts for the self-driving car */
class CarVisualization {
    constructor() {
        this.charts = {};
        this.dataBuffers = {
            speed: [],
            steering: [],
            ultrasonic: [],
            timestamps: []
        };
        this.maxPoints = 100;
    }

    init() {
        this.createSpeedChart();
        this.createSensorChart();
        this.startRealtimeUpdates();
    }

    createSpeedChart() {
        const canvas = document.getElementById('speed-chart');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');
        this.charts.speed = { canvas: canvas, ctx: ctx };
    }

    createSensorChart() {
        const canvas = document.getElementById('sensor-chart');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');
        this.charts.sensor = { canvas: canvas, ctx: ctx };
    }

    addDataPoint(sensorType, value) {
        const now = Date.now();
        this.dataBuffers[sensorType].push({ x: now, y: value });
        this.dataBuffers.timestamps.push(now);

        // Keep only recent data
        if (this.dataBuffers[sensorType].length > this.maxPoints) {
            this.dataBuffers[sensorType].shift();
        }
        if (this.dataBuffers.timestamps.length > this.maxPoints) {
            this.dataBuffers.timestamps.shift();
        }
    }

    drawLineChart(canvasId, data, color = '#2563eb', label = '') {
        const chart = this.charts[canvasId === 'speed-chart' ? 'speed' : 'sensor'];
        if (!chart) return;

        const { canvas, ctx } = chart;
        const width = canvas.width;
        const height = canvas.height;
        const padding = 40;

        ctx.clearRect(0, 0, width, height);

        if (data.length < 2) return;

        // Find min/max
        const values = data.map(d => d.y);
        const minVal = Math.min(...values);
        const maxVal = Math.max(...values);
        const range = maxVal - minVal || 1;

        // Draw grid
        ctx.strokeStyle = '#334155';
        ctx.lineWidth = 0.5;
        for (let i = 0; i <= 4; i++) {
            const y = padding + (height - 2 * padding) * i / 4;
            ctx.beginPath();
            ctx.moveTo(padding, y);
            ctx.lineTo(width - padding, y);
            ctx.stroke();
        }

        // Draw line
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.beginPath();

        data.forEach((point, i) => {
            const x = padding + (width - 2 * padding) * i / (data.length - 1);
            const y = padding + (height - 2 * padding) * (1 - (point.y - minVal) / range);
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        });

        ctx.stroke();

        // Draw label
        ctx.fillStyle = '#94a3b8';
        ctx.font = '12px sans-serif';
        ctx.fillText(label, padding, padding - 10);
        ctx.fillText(maxVal.toFixed(1), 5, padding + 5);
        ctx.fillText(minVal.toFixed(1), 5, height - padding + 5);
    }

    startRealtimeUpdates() {
        // Listen to WebSocket data
        if (window.carWS) {
            window.carWS.on('speed', (data) => {
                this.addDataPoint('speed', data.value);
                this.drawLineChart('speed-chart', this.dataBuffers.speed, '#2563eb', 'Speed');
            });

            window.carWS.on('ultrasonic', (data) => {
                this.addDataPoint('ultrasonic', data.value);
                this.drawLineChart('sensor-chart', this.dataBuffers.ultrasonic, '#22c55e', 'Distance (cm)');
            });
        }

        // Fallback: update every 500ms
        setInterval(() => {
            if (this.dataBuffers.speed.length > 0) {
                this.drawLineChart('speed-chart', this.dataBuffers.speed, '#2563eb', 'Speed');
            }
            if (this.dataBuffers.ultrasonic.length > 0) {
                this.drawLineChart('sensor-chart', this.dataBuffers.ultrasonic, '#22c55e', 'Distance (cm)');
            }
        }, 500);
    }
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    window.viz = new CarVisualization();
    window.viz.init();
});
