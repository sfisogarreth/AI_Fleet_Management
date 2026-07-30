/**
 * Enhanced Dashboard UI, AI Overlay, and Telemetry Charts.
 */
document.addEventListener('DOMContentLoaded', () => {
    // ===== 1. TELEMETRY LISTENER =====
    const telemetryBuffers = {
        speed: [],
        steering: [],
        battery: [],
        temp: []
    };
    const MAX_BUFFER = 300;

    window.addEventListener('twin_telemetry', (e) => {
        const data = e.detail;
        const now = Date.now();

        // Update DOM readouts with animation frame batching
        requestAnimationFrame(() => {
            updateElement('val-speed', data.speed?.toFixed(2) ?? '--');
            updateElement('val-steering', data.steering?.toFixed(2) ?? '--');
            updateElement('val-battery', data.battery?.toFixed(1) ?? '--');
            updateElement('val-temp', data.temperature?.toFixed(1) ?? '--');
            updateElement('val-obstacle', data.obstacle_distance_cm?.toFixed(1) ?? '--');
            updateElement('val-distance', data.distance?.toFixed(1) ?? '--');

            // Update steering wheel rotation
            const wheel = document.querySelector('.steering-wheel');
            if (wheel && data.steering !== undefined) {
                wheel.style.transform = `rotate(${-data.steering}deg)`;
            }

            // Update speed gauge
            updateSpeedGauge(data.speed ?? 0);

            // Log significant events
            if (data.obstacle_distance_cm < 50) {
                addLog(`⚠️ COLLISION WARNING: ${data.obstacle_distance_cm.toFixed(1)}cm`, 'warn');
            }
        });

        // Buffer chart data
        if (data.speed !== undefined) telemetryBuffers.speed.push({ x: now, y: data.speed });
        if (data.steering !== undefined) telemetryBuffers.steering.push({ x: now, y: data.steering });
        if (data.battery !== undefined) telemetryBuffers.battery.push({ x: now, y: data.battery });
        if (data.temperature !== undefined) telemetryBuffers.temp.push({ x: now, y: data.temperature });

        // Trim buffers
        Object.values(telemetryBuffers).forEach(buf => {
            if (buf.length > MAX_BUFFER) buf.shift();
        });
    });

    function updateElement(id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    }

    // ===== 2. CHARTS =====
    let charts = {};
    const chartColors = {
        speed: '#22c55e',
        steering: '#2563eb',
        battery: '#f59e0b',
        temp: '#ef4444'
    };

    function initCharts() {
        const commonOptions = {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            interaction: { intersect: false, mode: 'index' },
            plugins: { legend: { display: false }, tooltip: { enabled: true } },
            scales: {
                x: { display: false, type: 'linear' },
                y: { 
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#94a3b8', font: { size: 10 } }
                }
            },
            elements: {
                point: { radius: 0, hitRadius: 6 },
                line: { tension: 0.3, borderWidth: 2 }
            }
        };

        const configs = {
            'chart-speed': { label: 'Speed (m/s)', color: chartColors.speed, min: 0, max: 5 },
            'chart-steering': { label: 'Steering (°)', color: chartColors.steering, min: -45, max: 45 },
            'chart-battery': { label: 'Battery (%)', color: chartColors.battery, min: 0, max: 100 },
            'chart-temp': { label: 'Temp (°C)', color: chartColors.temp, min: 20, max: 80 }
        };

        Object.entries(configs).forEach(([id, cfg]) => {
            const ctx = document.getElementById(id)?.getContext('2d');
            if (!ctx) return;
            
            charts[id] = new Chart(ctx, {
                type: 'line',
                data: {
                    datasets: [{
                        label: cfg.label,
                        data: [],
                        borderColor: cfg.color,
                        backgroundColor: cfg.color + '20',
                        fill: true
                    }]
                },
                options: {
                    ...commonOptions,
                    scales: {
                        ...commonOptions.scales,
                        y: { ...commonOptions.scales.y, min: cfg.min, max: cfg.max }
                    }
                }
            });
        });
    }

    // Update charts at 10Hz (100ms) to save CPU
    setInterval(() => {
        const range = parseInt(document.getElementById('chart-time-range')?.value || 100);
        
        Object.entries(telemetryBuffers).forEach(([key, buf]) => {
            const chartId = `chart-${key}`;
            const chart = charts[chartId];
            if (!chart) return;
            
            const sliced = buf.slice(-range);
            chart.data.datasets[0].data = sliced.map(p => ({ x: p.x, y: p.y }));
            chart.update('none'); // efficient update
        });
    }, 100);

    // ===== 3. AI VISION OVERLAY SYSTEM =====
    const video = document.getElementById('simulated-camera');
    const canvas = document.getElementById('ai-overlay');
    const ctx = canvas?.getContext('2d');
    const hiddenCanvas = document.createElement('canvas');
    const hiddenCtx = hiddenCanvas.getContext('2d');

    let isInferencing = false;
    let inferenceStats = { fps: 0, lastTime: performance.now(), frameCount: 0 };
    let lastInferenceTime = 0;
    const INFERENCE_INTERVAL = 150; // ms between inference calls (max ~6.6 FPS)

    function resizeCanvas() {
        if (!video || !canvas) return;
        const dpr = window.devicePixelRatio || 1;
        const rect = video.getBoundingClientRect();
        
        canvas.width = rect.width * dpr;
        canvas.height = rect.height * dpr;
        canvas.style.width = rect.width + 'px';
        canvas.style.height = rect.height + 'px';
        ctx?.scale(dpr, dpr);
        
        hiddenCanvas.width = video.videoWidth || 640;
        hiddenCanvas.height = video.videoHeight || 480;
    }

    if (video) {
        video.addEventListener('loadedmetadata', resizeCanvas);
        video.addEventListener('play', () => {
            resizeCanvas();
            requestAnimationFrame(runInferenceLoop);
        });
    }
    window.addEventListener('resize', resizeCanvas);

    async function runInferenceLoop() {
        if (!video?.videoWidth || isInferencing || !ctx) {
            requestAnimationFrame(runInferenceLoop);
            return;
        }

        const now = performance.now();
        inferenceStats.frameCount++;
        if (now - inferenceStats.lastTime >= 1000) {
            inferenceStats.fps = inferenceStats.frameCount;
            inferenceStats.frameCount = 0;
            inferenceStats.lastTime = now;
            const fpsEl = document.getElementById('inference-fps');
            if (fpsEl) fpsEl.textContent = `${inferenceStats.fps} FPS`;
        }

        // Throttle inference to save bandwidth/CPU
        if (now - lastInferenceTime < INFERENCE_INTERVAL) {
            requestAnimationFrame(runInferenceLoop);
            return;
        }
        lastInferenceTime = now;

        isInferencing = true;

        try {
            hiddenCtx.drawImage(video, 0, 0, hiddenCanvas.width, hiddenCanvas.height);
            const base64Image = hiddenCanvas.toDataURL('image/jpeg', 0.75);

            const controller = new AbortController();
            const timeout = setTimeout(() => controller.abort(), 5000);

            const response = await fetch('/api/ml/inference/all', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${localStorage.getItem('token') || ''}`
                },
                body: JSON.stringify({ image: base64Image, timestamp: Date.now() }),
                signal: controller.signal
            });
            clearTimeout(timeout);

            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const aiData = await response.json();

            renderOverlays(aiData);
            updateAICards(aiData);

        } catch (error) {
            if (error.name !== 'AbortError') {
                console.error('Inference Error:', error);
            }
        } finally {
            isInferencing = false;
            requestAnimationFrame(runInferenceLoop);
        }
    }

    function renderOverlays(aiData) {
        if (!ctx || !canvas) return;
        const rect = video.getBoundingClientRect();
        const scaleX = rect.width / hiddenCanvas.width;
        const scaleY = rect.height / hiddenCanvas.height;

        ctx.clearRect(0, 0, rect.width, rect.height);

        // Obstacle bounding boxes
        if (aiData.obstacle?.detections) {
            aiData.obstacle.detections.forEach(det => {
                if (det.bounding_box?.length === 4) {
                    const [x, y, w, h] = det.bounding_box;
                    const sx = x * scaleX, sy = y * scaleY, sw = w * scaleX, sh = h * scaleY;

                    ctx.strokeStyle = '#ff0044';
                    ctx.lineWidth = 3;
                    ctx.strokeRect(sx, sy, sw, sh);

                    ctx.fillStyle = 'rgba(255, 0, 68, 0.2)';
                    ctx.fillRect(sx, sy, sw, sh);

                    ctx.fillStyle = '#ff0044';
                    ctx.font = 'bold 14px Inter, system-ui, sans-serif';
                    ctx.shadowColor = 'rgba(0,0,0,0.8)';
                    ctx.shadowBlur = 4;
                    ctx.fillText(`${det.class} ${(det.confidence * 100).toFixed(0)}%`, sx + 4, sy - 8);
                    ctx.shadowBlur = 0;
                }
            });
        }

        // Lane tracking
        if (aiData.lines?.track_center_x !== null) {
            const cx = aiData.lines.track_center_x * scaleX;
            const cy = aiData.lines.track_center_y * scaleY;

            // Target dot with glow
            ctx.beginPath();
            ctx.arc(cx, cy, 10, 0, Math.PI * 2);
            ctx.fillStyle = '#00ffcc';
            ctx.shadowColor = '#00ffcc';
            ctx.shadowBlur = 15;
            ctx.fill();
            ctx.shadowBlur = 0;

            // Trajectory line
            ctx.beginPath();
            ctx.moveTo(rect.width / 2, rect.height);
            ctx.lineTo(cx, cy);
            ctx.strokeStyle = '#00ffcc';
            ctx.lineWidth = 3;
            ctx.setLineDash([8, 4]);
            ctx.stroke();
            ctx.setLineDash([]);

            // Steering angle arc
            const angle = (aiData.lines.steering_angle || 0) * (Math.PI / 180);
            ctx.beginPath();
            ctx.arc(rect.width / 2, rect.height, 60, -Math.PI/2 - angle/2, -Math.PI/2 + angle/2);
            ctx.strokeStyle = 'rgba(0, 255, 204, 0.5)';
            ctx.lineWidth = 2;
            ctx.stroke();
        }
    }

    function updateAICards(aiData) {
        if (aiData.color) {
            updateElement('ai-color-class', aiData.color.class);
            updateElement('ai-color-conf', (aiData.color.confidence * 100).toFixed(1) + '%');
            updateElement('ai-color-time', aiData.color.processing_time_ms);
            const status = document.getElementById('ai-color-status');
            if (status) {
                status.textContent = aiData.color.class.toUpperCase();
                status.className = `ai-status badge ${aiData.color.class === 'red' ? 'badge-danger' : aiData.color.class === 'green' ? 'badge-success' : 'badge-warning'}`;
            }
        }

        if (aiData.lines) {
            updateElement('ai-line-cte', aiData.lines.cross_track_error?.toFixed(3) ?? '--');
            updateElement('ai-line-steer', aiData.lines.steering_angle?.toFixed(2) ?? '--');
            updateElement('ai-line-time', aiData.lines.processing_time_ms ?? '--');
        }

        if (aiData.obstacle?.detections?.[0]) {
            const det = aiData.obstacle.detections[0];
            updateElement('ai-obs-class', det.class);
            updateElement('ai-obs-conf', (det.confidence * 100).toFixed(1) + '%');
            updateElement('ai-obs-time', aiData.obstacle.processing_time_ms ?? '--');
            const status = document.getElementById('ai-obs-status');
            if (status) {
                status.textContent = 'DETECTED';
                status.className = 'ai-status badge badge-warning';
            }
        } else {
            updateElement('ai-obs-class', 'Clear');
            updateElement('ai-obs-conf', '0.0%');
            const status = document.getElementById('ai-obs-status');
            if (status) {
                status.textContent = 'CLEAR';
                status.className = 'ai-status badge badge-success';
            }
        }

        // Update camera overlay badges
        const trafficBadge = document.getElementById('overlay-traffic');
        const obsBadge = document.getElementById('overlay-obstacle');
        if (trafficBadge && aiData.color) {
            trafficBadge.textContent = `🚦 ${aiData.color.class.toUpperCase()}`;
            trafficBadge.className = `overlay-badge ${aiData.color.class}`;
        }
        if (obsBadge) {
            const hasObs = aiData.obstacle?.detections?.length > 0;
            obsBadge.textContent = hasObs ? `📦 ${aiData.obstacle.detections[0].class}` : '📦 Clear';
            obsBadge.className = `overlay-badge ${hasObs ? 'warn' : ''}`;
        }
    }

    // ===== 4. SPEED GAUGE SVG =====
    function updateSpeedGauge(speed) {
        const maxSpeed = 5; // m/s
        const pct = Math.min(speed / maxSpeed, 1);
        const circumference = 2 * Math.PI * 58;
        const offset = circumference - (pct * circumference);
        const circle = document.getElementById('speed-gauge-circle');
        const valueEl = document.getElementById('speed-gauge-value');
        if (circle) circle.style.strokeDashoffset = offset;
        if (valueEl) valueEl.textContent = speed.toFixed(1);
    }

    // ===== 5. LOG SYSTEM =====
    const logConsole = document.getElementById('log-console');
    const MAX_LOGS = 200;
    let logCount = 0;

    window.addLog = function(message, type = 'info') {
        if (!logConsole) return;
        const entry = document.createElement('div');
        entry.className = `log-entry ${type}`;
        const time = new Date().toLocaleTimeString('en-US', { hour12: false });
        entry.textContent = `[${time}] ${message}`;
        entry.style.opacity = '0';
        logConsole.appendChild(entry);
        
        // Fade in
        requestAnimationFrame(() => entry.style.opacity = '1');
        
        logCount++;
        if (logCount > MAX_LOGS) {
            logConsole.removeChild(logConsole.firstChild);
            logCount--;
        }
        logConsole.scrollTop = logConsole.scrollHeight;
    };

    window.clearLog = function() {
        if (logConsole) {
            logConsole.innerHTML = '';
            logCount = 0;
        }
    };

    // ===== 6. CONTROLS =====
    window.updateSpeedLabel = function(val) {
        updateElement('lbl-speed', val);
    };
    window.updateSteerLabel = function(val) {
        updateElement('lbl-steer', val);
    };

    window.setMode = function(mode) {
        document.querySelectorAll('.mode-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.mode === mode);
        });
        const badge = document.getElementById('mode-badge');
        if (badge) {
            const configs = {
                manual: { text: 'MANUAL', class: 'badge-info' },
                auto: { text: 'AUTO (DQN)', class: 'badge-success' },
                assist: { text: 'ASSIST', class: 'badge-warning' }
            };
            const cfg = configs[mode];
            badge.textContent = cfg.text;
            badge.className = `badge ${cfg.class}`;
        }
        addLog(`Mode switched to ${mode.toUpperCase()}`, 'info');
    };

    window.sendCommand = function() {
        const speed = document.getElementById('slider-speed')?.value || 0;
        const steer = document.getElementById('slider-steer')?.value || 0;
        addLog(`Command sent: speed=${speed}%, steer=${steer}°`, 'info');
        // Actual API call would go here
    };

    window.emergencyStop = function() {
        document.getElementById('slider-speed').value = 0;
        updateSpeedLabel(0);
        addLog('🛑 EMERGENCY STOP ACTIVATED', 'error');
        // Send e-stop command
        fetch('/api/control/estop', { 
            method: 'POST',
            headers: { 'Authorization': `Bearer ${localStorage.getItem('token') || ''}` }
        }).catch(() => {});
    };

    // ===== 7. KEYBOARD SHORTCUTS =====
    document.addEventListener('keydown', (e) => {
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
        
        switch(e.key.toLowerCase()) {
            case ' ':
                e.preventDefault();
                emergencyStop();
                break;
            case 'm':
                setMode('manual');
                break;
            case 'a':
                setMode('auto');
                break;
            case 's':
                setMode('assist');
                break;
            case 'arrowup':
                e.preventDefault();
                const sUp = document.getElementById('slider-speed');
                if (sUp) { sUp.value = Math.min(100, parseInt(sUp.value) + 5); updateSpeedLabel(sUp.value); }
                break;
            case 'arrowdown':
                e.preventDefault();
                const sDown = document.getElementById('slider-speed');
                if (sDown) { sDown.value = Math.max(-100, parseInt(sDown.value) - 5); updateSpeedLabel(sDown.value); }
                break;
            case 'arrowleft':
                e.preventDefault();
                const stLeft = document.getElementById('slider-steer');
                if (stLeft) { stLeft.value = Math.max(-45, parseInt(stLeft.value) - 2); updateSteerLabel(stLeft.value); }
                break;
            case 'arrowright':
                e.preventDefault();
                const stRight = document.getElementById('slider-steer');
                if (stRight) { stRight.value = Math.min(45, parseInt(stRight.value) + 2); updateSteerLabel(stRight.value); }
                break;
        }
    });

    // ===== 8. INIT =====
    initCharts();
    addLog('Dashboard initialized', 'info');
    addLog('Telemetry stream connecting...', 'info');
});