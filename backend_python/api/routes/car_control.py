"""Enhanced Car Control — a steering wheel with safety guards and telemetry feedback."""
from flask import Blueprint, request, jsonify, current_app
from api.routes.auth import token_required
from config import get_config
from data_pipeline.stream_processor import get_stream_processor
from data_pipeline.serial_reader import SerialReader
import time

car_control_bp = Blueprint('car_control', __name__)
_config = get_config()


def get_vehicle_bridge():
    """
    Get the ONE shared vehicle bridge (singleton).
    FIXED: Was creating a new StreamProcessor every call.
    """
    return get_stream_processor().vehicle_bridge


@car_control_bp.route('/move', methods=['POST'])
@token_required
def move():
    """
    Send movement command with physics validation.
    Returns the car's actual state AFTER applying the command.
    """
    data = request.get_json() or {}
    
    # Validate inputs exist and are numbers
    try:
        speed = float(data.get('speed', 0.0))
        steering = float(data.get('steering', 0.0))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'Speed and steering must be numbers.'}), 400
    
    # Clamp to safety limits (seatbelts)
    speed = max(_config.MIN_SPEED_UNITS, min(_config.MAX_SPEED_UNITS, speed))
    steering = max(-_config.MAX_TURN_ANGLE_DEG, min(_config.MAX_TURN_ANGLE_DEG, steering))
    
    bridge = get_vehicle_bridge()
    
    if bridge.simulation_mode:
        # FIXED: Don't teleport the car. Send command through proper physics.
        # Convert frontend (-100 to 100) to physics units (m/s)
        target_speed_mps = (speed / 100.0) * bridge.twin_env.max_speed
        target_steering_rad = (steering / _config.MAX_TURN_ANGLE_DEG) * bridge.twin_env.max_steering
        
        # Store as "targets" for the next physics tick
        bridge.twin_env._speed_target = target_speed_mps
        bridge.twin_env._steering_target = target_steering_rad
        
        # Immediately step physics once so the dashboard sees the result
        action_idx = _map_to_action_idx(speed, steering)
        _, _, _, telemetry = bridge.twin_env.step(action_idx)
        
        return jsonify({
            'success': True,
            'status': 'simulated',
            'commanded': {'speed': speed, 'steering': steering},
            'actual': telemetry,
            'mode': bridge.simulation_mode
        })
    else:
        # Real hardware: send serial command
        command = {
            'cmd': 'move',
            'speed': speed,
            'steering': steering,
            'timestamp': time.time()
        }
        try:
            bridge.send_command(command)
            return jsonify({
                'success': True,
                'status': 'sent_to_hardware',
                'commanded': {'speed': speed, 'steering': steering}
            })
        except Exception as e:
            current_app.logger.error(f"Hardware write failed: {e}")
            return jsonify({'success': False, 'error': 'Hardware communication failed.'}), 500


@car_control_bp.route('/stop', methods=['POST'])
@token_required
def stop():
    """Emergency stop — zeros EVERYTHING."""
    bridge = get_vehicle_bridge()
    
    if bridge.simulation_mode:
        # Reset physics targets
        bridge.twin_env._speed_target = 0.0
        bridge.twin_env._steering_target = 0.0
        bridge.twin_env.speed = 0.0
        
        return jsonify({
            'success': True,
            'status': 'simulated_stop',
            'message': 'Emergency stop executed. Speed and steering zeroed.',
            'actual': bridge.twin_env._get_telemetry()
        })
    else:
        try:
            bridge.send_command({'cmd': 'emergency_stop'})
            return jsonify({
                'success': True,
                'status': 'hardware_stop',
                'message': 'Emergency stop signal sent to vehicle.'
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500


@car_control_bp.route('/mode', methods=['POST'])
@token_required
def set_mode():
    """Set driving mode with validation and current state feedback."""
    data = request.get_json() or {}
    mode = data.get('mode', 'manual').lower().strip()
    valid_modes = ['manual', 'auto', 'assist']
    
    if mode not in valid_modes:
        return jsonify({
            'success': False,
            'error': f'Invalid mode. Must be one of: {valid_modes}'
        }), 400
    
    bridge = get_vehicle_bridge()
    previous_mode = getattr(bridge, 'current_mode', 'unknown')
    bridge.current_mode = mode
    
    # Notify hardware if connected
    if not bridge.simulation_mode:
        try:
            bridge.send_command({'cmd': 'set_mode', 'mode': mode})
        except Exception as e:
            current_app.logger.warning(f"Failed to send mode to hardware: {e}")
    
    return jsonify({
        'success': True,
        'mode': mode,
        'previous_mode': previous_mode,
        'status': 'active',
        'simulation': bridge.simulation_mode
    })


@car_control_bp.route('/status', methods=['GET'])
@token_required
def get_status():
    """Get current vehicle telemetry snapshot."""
    bridge = get_vehicle_bridge()
    
    telemetry = {}
    if bridge.simulation_mode and bridge.twin_env:
        telemetry = bridge.twin_env._get_telemetry()
    
    return jsonify({
        'success': True,
        'mode': getattr(bridge, 'current_mode', 'unknown'),
        'simulation': bridge.simulation_mode,
        'telemetry': telemetry
    })


def _map_to_action_idx(speed, steering):
    """
    Helper: Convert continuous speed/steering to discrete action index.
    The DQN environment uses 9 actions: [steer_left/mid/right] x [stop/half/full]
    """
    # Steering: -45=left, 0=center, 45=right
    if steering < -15:
        steer_idx = 0  # Left
    elif steering > 15:
        steer_idx = 2  # Right
    else:
        steer_idx = 1  # Center
    
    # Throttle: -100=reverse/stop, 0=stop, 50=half, 100=full
    if speed <= 0:
        throttle_idx = 0  # Stop
    elif speed < 50:
        throttle_idx = 1  # Half
    else:
        throttle_idx = 2  # Full
    
    return steer_idx * 3 + throttle_idx