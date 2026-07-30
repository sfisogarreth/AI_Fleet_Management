"""Enhanced ML Inference — an AI eye doctor with patient records and speed limits."""
from flask import Blueprint, request, jsonify, current_app
from api.routes.auth import token_required
from database.connection import db
from database.models import MLPrediction
import numpy as np
import cv2
import base64
from io import BytesIO
from PIL import Image
import time
import hashlib

ml_models_bp = Blueprint('ml_models', __name__)

# Lazy-loaded models (loaded on first use to save startup RAM)
_color_classifier = None
_line_detector = None
_obstacle_recognizer = None

# Simple cache: hash of image -> results (last 30 seconds)
_result_cache = {}
CACHE_TTL_SECONDS = 30


def _get_cache_key(image_bytes):
    """Create a fingerprint of the image for caching."""
    return hashlib.md5(image_bytes).hexdigest()


def get_color_classifier():
    global _color_classifier
    if _color_classifier is None:
        from ai_engine.machine_learning.color_classifier import ColorClassifier
        _color_classifier = ColorClassifier()
    return _color_classifier


def get_line_detector():
    global _line_detector
    if _line_detector is None:
        from ai_engine.machine_learning.line_detector import LineDetector
        from config import get_config
        _line_detector = LineDetector(threshold_value=get_config().LINE_DETECTION_THRESHOLD)
    return _line_detector


def get_obstacle_recognizer():
    global _obstacle_recognizer
    if _obstacle_recognizer is None:
        from ai_engine.machine_learning.obstacle_recognizer import ObstacleRecognizer
        from config import get_config
        _obstacle_recognizer = ObstacleRecognizer(get_config().OBSTACLE_MODEL_PATH)
    return _obstacle_recognizer


def decode_image(base64_string):
    """
    Safely decode base64 image with validation.
    Returns OpenCV BGR image or raises ValueError.
    """
    if not base64_string or not isinstance(base64_string, str):
        raise ValueError("Image data must be a non-empty string.")
    
    # Strip data URI header if present
    if "base64," in base64_string:
        base64_string = base64_string.split("base64,")[1]
    
    # Validate it's actually base64
    try:
        img_data = base64.b64decode(base64_string, validate=True)
    except Exception:
        raise ValueError("Invalid base64 encoding.")
    
    if len(img_data) == 0:
        raise ValueError("Empty image data.")
    
    if len(img_data) > 10 * 1024 * 1024:  # 10MB limit
        raise ValueError("Image too large. Max 10MB.")
    
    # Open with PIL first (better error messages)
    try:
        img = Image.open(BytesIO(img_data))
    except Exception:
        raise ValueError("Invalid image format.")
    
    # Convert to numpy/OpenCV
    img_array = np.array(img)
    if img_array.size == 0:
        raise ValueError("Empty image.")
    
    # Handle different color channels
    if len(img_array.shape) == 2:
        # Grayscale -> BGR
        img_array = cv2.cvtColor(img_array, cv2.COLOR_GRAY2BGR)
    elif img_array.shape[2] == 4:
        # RGBA -> BGR
        img_array = cv2.cvtColor(img_array, cv2.COLOR_RGBA2BGR)
    elif img_array.shape[2] == 3:
        # RGB -> BGR
        img_array = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
    
    return img_array


def _log_prediction(model_type, prediction, confidence, processing_time, raw_output):
    """Save AI diagnosis to the database for later analysis."""
    try:
        pred = MLPrediction(
            model_type=model_type,
            prediction=str(prediction),
            confidence=float(confidence) if confidence else 0.0,
            processing_time_ms=float(processing_time),
            input_summary=str(raw_output)[:500]  # Truncate to avoid huge DB rows
        )
        db.session.add(pred)
        db.session.commit()
    except Exception as e:
        current_app.logger.error(f"Failed to log ML prediction: {e}")
        db.session.rollback()


@ml_models_bp.route('/inference/all', methods=['POST'])
@token_required
def run_all_inference():
    """
    Run all 3 AI models on one camera frame.
    Returns a complete diagnosis with timing.
    """
    start_time = time.time()
    data = request.get_json()
    
    if not data:
        return jsonify({'success': False, 'error': 'No JSON payload provided.'}), 400
    
    image_b64 = data.get('image')
    if not image_b64:
        return jsonify({'success': False, 'error': 'No image provided.'}), 400
    
    try:
        # Check cache first (same frame sent twice?)
        cache_key = _get_cache_key(image_b64.encode())
        if cache_key in _result_cache:
            cached = _result_cache[cache_key]
            if time.time() - cached['timestamp'] < CACHE_TTL_SECONDS:
                return jsonify({'success': True, 'cached': True, 'results': cached['results']})
        
        # Decode and validate image
        image = decode_image(image_b64)
        h, w = image.shape[:2]
        
        results = {
            'image_meta': {'width': w, 'height': h, 'channels': image.shape[2] if len(image.shape) > 2 else 1},
            'models': {}
        }
        
        # 1. Traffic Light Detection
        t0 = time.time()
        classifier = get_color_classifier()
        color_result = classifier.predict(image)
        color_time = (time.time() - t0) * 1000
        results['models']['color'] = {**color_result, 'server_time_ms': round(color_time, 2)}
        _log_prediction('color_classifier', color_result['class'], color_result.get('confidence'), color_time, {})
        
        # 2. Lane Detection
        t0 = time.time()
        detector = get_line_detector()
        cx, cy, p_time, confidence, poly = detector.process_frame(image)
        steering_angle = detector.get_steering_angle(image, cx, poly)
        line_time = (time.time() - t0) * 1000
        
        results['models']['lines'] = {
            'track_center_x': cx,
            'track_center_y': cy,
            'steering_angle': round(float(steering_angle), 2),
            'confidence': round(float(confidence), 2),
            'server_time_ms': round(line_time, 2)
        }
        _log_prediction('line_detector', f'cx={cx},steer={steering_angle:.1f}', confidence, line_time, {})
        
        # 3. Obstacle Detection
        t0 = time.time()
        recognizer = get_obstacle_recognizer()
        obstacle_result = recognizer.predict(image)
        obs_time = (time.time() - t0) * 1000
        results['models']['obstacle'] = {**obstacle_result, 'server_time_ms': round(obs_time, 2)}
        
        for det in obstacle_result.get('detections', []):
            if det['class'] != 'clear':
                _log_prediction('obstacle_recognizer', det['class'], det.get('confidence'), obs_time, det)
        
        # Total time
        total_time = (time.time() - start_time) * 1000
        results['total_time_ms'] = round(total_time, 2)
        
        # Cache result
        _result_cache[cache_key] = {'timestamp': time.time(), 'results': results}
        
        return jsonify({'success': True, 'cached': False, 'results': results})
        
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        current_app.logger.error(f"Inference error: {e}", exc_info=True)
        return jsonify({'success': False, 'error': 'Inference pipeline failed.'}), 500


@ml_models_bp.route('/inference/color', methods=['POST'])
@token_required
def inference_color():
    """Run ONLY the traffic light classifier (faster if you just need this)."""
    data = request.get_json()
    if not data or 'image' not in data:
        return jsonify({'success': False, 'error': 'No image provided.'}), 400
    
    try:
        image = decode_image(data['image'])
        result = get_color_classifier().predict(image)
        return jsonify({'success': True, 'model': 'color_classifier', 'result': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@ml_models_bp.route('/inference/lines', methods=['POST'])
@token_required
def inference_lines():
    """Run ONLY the lane detector."""
    data = request.get_json()
    if not data or 'image' not in data:
        return jsonify({'success': False, 'error': 'No image provided.'}), 400
    
    try:
        image = decode_image(data['image'])
        detector = get_line_detector()
        cx, cy, p_time, confidence, poly = detector.process_frame(image)
        return jsonify({
            'success': True,
            'model': 'line_detector',
            'result': {
                'track_center_x': cx,
                'track_center_y': cy,
                'steering_angle': round(float(detector.get_steering_angle(image, cx, poly)), 2),
                'confidence': round(float(confidence), 2)
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@ml_models_bp.route('/inference/obstacle', methods=['POST'])
@token_required
def inference_obstacle():
    """Run ONLY the obstacle recognizer."""
    data = request.get_json()
    if not data or 'image' not in data:
        return jsonify({'success': False, 'error': 'No image provided.'}), 400
    
    try:
        image = decode_image(data['image'])
        result = get_obstacle_recognizer().predict(image)
        return jsonify({'success': True, 'model': 'obstacle_recognizer', 'result': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500