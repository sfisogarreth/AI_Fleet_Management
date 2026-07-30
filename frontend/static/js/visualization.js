/**
 * Enhanced 2D Spatial Visualization Engine.
 * Features: zoom/pan, minimap, grid, track width, smooth trails.
 */
document.addEventListener('DOMContentLoaded', () => {
    const canvas = document.getElementById('track-map');
    if (!canvas) return;
    
    const ctx = canvas.getContext('2d', { alpha: false }); // Optimize for no transparency on base
    
    // UI Elements
    const hud = {
        x: document.getElementById('hud-x'),
        y: document.getElementById('hud-y'),
        heading: document.getElementById('hud-heading'),
        speed: document.getElementById('hud-speed'),
        radar: document.getElementById('hud-radar'),
        zone: document.getElementById('hud-zone')
    };

    // Vehicle State
    let carState = { x: 0, y: 0, speed: 0, steering: 0, obstacle_cm: 200 };
    const pathHistory = [];
    const MAX_HISTORY = 400;
    const PPM = 40; // Pixels per meter (slightly higher res)

    // Camera System
    let camera = { x: 0, y: 0, zoom: 1, targetZoom: 1, targetX: 0 };
    let isDragging = false;
    let lastMouse = { x: 0, y: 0 };
    let cameraMode = 'follow'; // 'follow' or 'free'

    // Track Geometry
    const TRACK_LENGTH = 70;
    const TRACK_WIDTH_METERS = 0.6; // 60cm wide track

    function getTrackCenter(x) {
        if (x <= 20) return 0;
        return 2.0 * Math.sin((2 * Math.PI / 20.0) * (x - 20.0));
    }

    function getTrackTangent(x) {
        if (x <= 20) return 0;
        return 2.0 * (2 * Math.PI / 20.0) * Math.cos((2 * Math.PI / 20.0) * (x - 20.0));
    }

    // Resize handling with DPR support
    let dpr = window.devicePixelRatio || 1;
    function resize() {
        dpr = window.devicePixelRatio || 1;
        const parent = canvas.parentElement;
        canvas.width = parent.clientWidth * dpr;
        canvas.height = parent.clientHeight * dpr;
        canvas.style.width = parent.clientWidth + 'px';
        canvas.style.height = parent.clientHeight + 'px';
        ctx.scale(dpr, dpr);
    }
    window.addEventListener('resize', () => { resize(); requestAnimationFrame(renderLoop); });
    resize();

    // Telemetry Listener
    window.addEventListener('twin_telemetry', (e) => {
        const prevX = carState.x;
        carState = e.detail;
        
        // Update HUD
        if (hud.x) hud.x.textContent = carState.x.toFixed(2);
        if (hud.y) hud.y.textContent = carState.y.toFixed(2);
        if (hud.heading) hud.heading.textContent = carState.steering.toFixed(2);
        if (hud.speed) hud.speed.textContent = carState.speed?.toFixed(2) ?? '0.00';
        
        const radarMeters = (carState.obstacle_cm / 100).toFixed(2);
        if (hud.radar) hud.radar.textContent = `${radarMeters} m`;
        
        if (hud.zone) {
            if (carState.obstacle_cm < 30) {
                hud.zone.textContent = 'COLLISION IMMINENT';
                hud.zone.className = 'danger blink';
            } else if (carState.obstacle_cm < 50) {
                hud.zone.textContent = 'PROXIMITY WARNING';
                hud.zone.className = 'warn';
            } else {
                hud.zone.textContent = 'SAFE';
                hud.zone.className = 'safe';
            }
        }

        // Save history (only if moved enough)
        if (pathHistory.length === 0 || Math.hypot(carState.x - prevX, carState.y - pathHistory[pathHistory.length-1].y) > 0.05) {
            pathHistory.push({ x: carState.x, y: carState.y, speed: carState.speed });
            if (pathHistory.length > MAX_HISTORY) pathHistory.shift();
        }

        // Camera follow
        if (cameraMode === 'follow') {
            camera.targetX = carState.x;
        }
    });

    // Camera Controls
    canvas.addEventListener('wheel', (e) => {
        e.preventDefault();
        const zoomSpeed = 0.001;
        camera.targetZoom = Math.max(0.5, Math.min(3, camera.targetZoom - e.deltaY * zoomSpeed));
    }, { passive: false });

    canvas.addEventListener('mousedown', (e) => {
        isDragging = true;
        lastMouse = { x: e.clientX, y: e.clientY };
        cameraMode = 'free';
    });

    window.addEventListener('mousemove', (e) => {
        if (!isDragging) return;
        const dx = (e.clientX - lastMouse.x) / (PPM * camera.zoom);
        camera.targetX -= dx;
        lastMouse = { x: e.clientX, y: e.clientY };
    });

    window.addEventListener('mouseup', () => { isDragging = false; });

    window.resetCamera = function() {
        cameraMode = 'follow';
        camera.targetZoom = 1;
        camera.targetX = carState.x;
    };

    // Smooth camera interpolation
    function updateCamera() {
        const lerp = 0.1;
        camera.x += (camera.targetX - camera.x) * lerp;
        camera.zoom += (camera.targetZoom - camera.zoom) * lerp;
    }

    // Coordinate transforms
    function worldToScreen(worldX, worldY) {
        const viewW = canvas.width / dpr;
        const viewH = canvas.height / dpr;
        const screenX = (worldX - camera.x) * PPM * camera.zoom + (viewW * 0.3);
        const screenY = (viewH / 2) - (worldY * PPM * camera.zoom);
        return { x: screenX, y: screenY };
    }

    function screenToWorld(screenX, screenY) {
        const viewW = canvas.width / dpr;
        const viewH = canvas.height / dpr;
        const worldX = camera.x + (screenX - viewW * 0.3) / (PPM * camera.zoom);
        const worldY = ((viewH / 2) - screenY) / (PPM * camera.zoom);
        return { x: worldX, y: worldY };
    }

    // ===== RENDERING =====
    function renderLoop() {
        const viewW = canvas.width / dpr;
        const viewH = canvas.height / dpr;

        updateCamera();

        // Background
        ctx.fillStyle = '#0b1120';
        ctx.fillRect(0, 0, viewW, viewH);

        // Grid
        drawGrid(viewW, viewH);

        // Visible range
        const metersVisibleX = (viewW / (PPM * camera.zoom));
        const startX = Math.max(0, camera.x - metersVisibleX * 0.3);
        const endX = Math.min(TRACK_LENGTH, camera.x + metersVisibleX * 0.7);

        // Track with width
        drawTrack(startX, endX);

        // Path history with speed-based color
        drawPathHistory();

        // Predicted trajectory
        drawPredictedPath();

        // Sensor cone
        drawSensorCone();

        // Car
        drawCar();

        // Minimap
        drawMinimap(viewW, viewH);

        // Crosshair at center
        drawCrosshair(viewW, viewH);

        requestAnimationFrame(renderLoop);
    }

    function drawGrid(viewW, viewH) {
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.03)';
        ctx.lineWidth = 1;
        
        const step = 5 * PPM * camera.zoom; // 5 meter grid
        const offsetX = ((camera.x * PPM * camera.zoom) % step);
        
        ctx.beginPath();
        for (let x = -offsetX; x < viewW; x += step) {
            ctx.moveTo(x, 0);
            ctx.lineTo(x, viewH);
        }
        for (let y = 0; y < viewH; y += step) {
            ctx.moveTo(0, y);
            ctx.lineTo(viewW, y);
        }
        ctx.stroke();
    }

    function drawTrack(startX, endX) {
        // Draw track as a filled polygon with width
        const leftPoints = [];
        const rightPoints = [];
        
        for (let x = startX; x <= endX; x += 0.2) {
            const cy = getTrackCenter(x);
            const tangent = getTrackTangent(x);
            const angle = Math.atan(tangent);
            const perp = angle + Math.PI / 2;
            const halfWidth = TRACK_WIDTH_METERS / 2;
            
            const lx = x + halfWidth * Math.cos(perp);
            const ly = cy + halfWidth * Math.sin(perp);
            const rx = x + halfWidth * Math.cos(perp + Math.PI);
            const ry = cy + halfWidth * Math.sin(perp + Math.PI);
            
            leftPoints.push(worldToScreen(lx, ly));
            rightPoints.push(worldToScreen(rx, ry));
        }

        if (leftPoints.length < 2) return;

        ctx.beginPath();
        leftPoints.forEach((p, i) => i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y));
        for (let i = rightPoints.length - 1; i >= 0; i--) {
            ctx.lineTo(rightPoints[i].x, rightPoints[i].y);
        }
        ctx.closePath();
        ctx.fillStyle = '#1e293b';
        ctx.fill();
        ctx.strokeStyle = '#334155';
        ctx.lineWidth = 1;
        ctx.stroke();

        // Centerline
        ctx.beginPath();
        for (let x = startX; x <= endX; x += 0.2) {
            const pt = worldToScreen(x, getTrackCenter(x));
            if (x === startX) ctx.moveTo(pt.x, pt.y);
            else ctx.lineTo(pt.x, pt.y);
        }
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.3)';
        ctx.lineWidth = 2;
        ctx.setLineDash([8, 8]);
        ctx.stroke();
        ctx.setLineDash([]);
    }

    function drawPathHistory() {
        if (pathHistory.length < 2) return;

        for (let i = 1; i < pathHistory.length; i++) {
            const prev = pathHistory[i - 1];
            const curr = pathHistory[i];
            const p1 = worldToScreen(prev.x, prev.y);
            const p2 = worldToScreen(curr.x, curr.y);
            
            const speedRatio = Math.min((curr.speed || 0) / 3, 1);
            const r = Math.floor(255 * speedRatio);
            const g = Math.floor(255 * (1 - speedRatio * 0.5));
            const b = 204;
            const alpha = (i / pathHistory.length) * 0.8 + 0.2;

            ctx.beginPath();
            ctx.moveTo(p1.x, p1.y);
            ctx.lineTo(p2.x, p2.y);
            ctx.strokeStyle = `rgba(${r}, ${g}, ${b}, ${alpha})`;
            ctx.lineWidth = 3;
            ctx.stroke();
        }
    }

    function drawPredictedPath() {
        const radHeading = carState.steering * (Math.PI / 180);
        const steps = 20;
        const dt = 0.1;
        let px = carState.x;
        let py = carState.y;
        
        ctx.beginPath();
        const startPt = worldToScreen(px, py);
        ctx.moveTo(startPt.x, startPt.y);

        for (let i = 0; i < steps; i++) {
            px += carState.speed * Math.cos(radHeading) * dt;
            py += carState.speed * Math.sin(radHeading) * dt;
            const pt = worldToScreen(px, py);
            ctx.lineTo(pt.x, pt.y);
        }
        
        ctx.strokeStyle = '#ff0044';
        ctx.lineWidth = 2;
        ctx.setLineDash([4, 4]);
        ctx.stroke();
        ctx.setLineDash([]);

        // Endpoint marker
        const endPt = worldToScreen(px, py);
        ctx.beginPath();
        ctx.arc(endPt.x, endPt.y, 4, 0, Math.PI * 2);
        ctx.fillStyle = '#ff0044';
        ctx.fill();
    }

    function drawSensorCone() {
        const radarDist = Math.min(carState.obstacle_cm / 100, 3); // cap at 3m for viz
        const radHeading = carState.steering * (Math.PI / 180);
        const fov = Math.PI / 6;
        
        const currentPt = worldToScreen(carState.x, carState.y);
        const p1 = worldToScreen(
            carState.x + radarDist * Math.cos(radHeading - fov),
            carState.y + radarDist * Math.sin(radHeading - fov)
        );
        const p2 = worldToScreen(
            carState.x + radarDist * Math.cos(radHeading + fov),
            carState.y + radarDist * Math.sin(radHeading + fov)
        );

        ctx.beginPath();
        ctx.moveTo(currentPt.x, currentPt.y);
        ctx.lineTo(p1.x, p1.y);
        ctx.arc(currentPt.x, currentPt.y, 
            Math.hypot(p1.x - currentPt.x, p1.y - currentPt.y), 
            Math.atan2(p1.y - currentPt.y, p1.x - currentPt.x),
            Math.atan2(p2.y - currentPt.y, p2.x - currentPt.x)
        );
        ctx.closePath();

        const isDanger = carState.obstacle_cm < 50;
        ctx.fillStyle = isDanger ? 'rgba(255, 0, 68, 0.25)' : 'rgba(255, 255, 0, 0.15)';
        ctx.fill();
        ctx.strokeStyle = isDanger ? '#ff0044' : 'rgba(255, 255, 0, 0.5)';
        ctx.lineWidth = 1;
        ctx.stroke();

        // Distance label
        if (carState.obstacle_cm < 200) {
            const midAngle = radHeading;
            const labelDist = radarDist * 0.7;
            const labelPt = worldToScreen(
                carState.x + labelDist * Math.cos(midAngle),
                carState.y + labelDist * Math.sin(midAngle)
            );
            ctx.fillStyle = isDanger ? '#ff0044' : '#fbbf24';
            ctx.font = 'bold 11px Inter, sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText(`${(carState.obstacle_cm / 100).toFixed(2)}m`, labelPt.x, labelPt.y);
            ctx.textAlign = 'start';
        }
    }

    function drawCar() {
        const currentPt = worldToScreen(carState.x, carState.y);
        const radHeading = carState.steering * (Math.PI / 180);
        
        ctx.save();
        ctx.translate(currentPt.x, currentPt.y);
        ctx.rotate(-radHeading);

        // Shadow
        ctx.fillStyle = 'rgba(0, 0, 0, 0.4)';
        ctx.fillRect(-0.22 * PPM, -0.12 * PPM, 0.44 * PPM, 0.24 * PPM);

        // Body
        ctx.fillStyle = '#0077ff';
        ctx.beginPath();
        ctx.roundRect(-0.2 * PPM, -0.1 * PPM, 0.4 * PPM, 0.2 * PPM, 4);
        ctx.fill();

        // Roof / cabin
        ctx.fillStyle = '#0055cc';
        ctx.fillRect(-0.05 * PPM, -0.08 * PPM, 0.15 * PPM, 0.16 * PPM);

        // Headlights
        ctx.fillStyle = '#fef08a';
        ctx.shadowColor = '#fef08a';
        ctx.shadowBlur = 10;
        ctx.fillRect(0.15 * PPM, -0.08 * PPM, 0.05 * PPM, 0.04 * PPM);
        ctx.fillRect(0.15 * PPM, 0.04 * PPM, 0.05 * PPM, 0.04 * PPM);
        ctx.shadowBlur = 0;

        // Taillights
        ctx.fillStyle = '#ef4444';
        ctx.fillRect(-0.2 * PPM, -0.08 * PPM, 0.03 * PPM, 0.04 * PPM);
        ctx.fillRect(-0.2 * PPM, 0.04 * PPM, 0.03 * PPM, 0.04 * PPM);

        // Direction indicator
        ctx.fillStyle = '#ffffff';
        ctx.font = '10px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('▲', 0, -0.15 * PPM);

        ctx.restore();
    }

    function drawMinimap(viewW, viewH) {
        const mmW = 160;
        const mmH = 60;
        const mmX = viewW - mmW - 16;
        const mmY = viewH - mmH - 16;
        const mmScaleX = mmW / TRACK_LENGTH;
        const mmScaleY = mmH / 6; // show ±3m vertically

        // Background
        ctx.fillStyle = 'rgba(15, 23, 42, 0.9)';
        ctx.strokeStyle = '#334155';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.roundRect(mmX, mmY, mmW, mmH, 6);
        ctx.fill();
        ctx.stroke();

        // Track line on minimap
        ctx.beginPath();
        for (let x = 0; x <= TRACK_LENGTH; x += 0.5) {
            const y = getTrackCenter(x);
            const sx = mmX + x * mmScaleX;
            const sy = mmY + mmH/2 - y * mmScaleY;
            if (x === 0) ctx.moveTo(sx, sy);
            else ctx.lineTo(sx, sy);
        }
        ctx.strokeStyle = 'rgba(255,255,255,0.3)';
        ctx.lineWidth = 2;
        ctx.stroke();

        // Car dot
        const carSX = mmX + Math.min(carState.x, TRACK_LENGTH) * mmScaleX;
        const carSY = mmY + mmH/2 - carState.y * mmScaleY;
        ctx.beginPath();
        ctx.arc(carSX, carSY, 3, 0, Math.PI * 2);
        ctx.fillStyle = '#00ffcc';
        ctx.fill();

        // Viewport indicator
        const visW = (viewW / (PPM * camera.zoom)) * mmScaleX;
        const visX = carSX - visW * 0.3;
        ctx.strokeStyle = 'rgba(0, 255, 204, 0.3)';
        ctx.lineWidth = 1;
        ctx.strokeRect(visX, mmY + 2, visW, mmH - 4);

        // Label
        ctx.fillStyle = '#94a3b8';
        ctx.font = '10px sans-serif';
        ctx.fillText('Track Overview', mmX + 6, mmY + 12);
    }

    function drawCrosshair(viewW, viewH) {
        const cx = viewW * 0.3;
        const cy = viewH / 2;
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.05)';
        ctx.lineWidth = 1;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.moveTo(cx, 0);
        ctx.lineTo(cx, viewH);
        ctx.moveTo(0, cy);
        ctx.lineTo(viewW, cy);
        ctx.stroke();
        ctx.setLineDash([]);
    }

    // FPS Counter
    let frameCount = 0;
    let lastFpsTime = performance.now();
    const fpsEl = document.getElementById('map-fps');
    
    function countFPS() {
        frameCount++;
        const now = performance.now();
        if (now - lastFpsTime >= 1000) {
            if (fpsEl) fpsEl.textContent = `${frameCount} FPS`;
            frameCount = 0;
            lastFpsTime = now;
        }
    }

    // Wrap renderLoop with FPS counter
    const originalRender = renderLoop;
    window.renderLoop = function() {
        countFPS();
        originalRender();
    };

    requestAnimationFrame(renderLoop);
});