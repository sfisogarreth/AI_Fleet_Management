"""ML model inference routes."""
from flask import Blueprint, request, jsonify
from api.routes.auth import token_required
import numpy as np
import cv2
import base64
from io import BytesIO
from PIL import Image
import config

ml_models_bp = Blueprint('ml_models', __name__)

# Lazy-loaded models
_color_classifier = None
_line_detector = None
_obstacle_recognizer = None


def get_color_classifier():
    """Lazy load color classifier."""
    global _color_classifier
    if _color_classifier is None:
        from ai_engine.machine_learning.color_classifier import ColorClassifier
        _color_classifier = ColorClassifier(config.COLOR_MODEL_PATH)
    return _color_classifier


def get_line_detector():
    """Lazy load line detector."""
    global _line_detector
    if _line_detector is None:
        from ai_engine.machine_learning.line_detector import LineDetector
        _line_detector = LineDetector()
    return _line_detector


def get_obstacle_recognizer():
    """Lazy load obstacle recognizer."""
    global _obstacle_recognizer
    if _obstacle_recognizer is None:
        from ai_engine.machine_learning.obstacle_recognizer import ObstacleRecognizer
        _obstacle_recognizer = ObstacleRecognizer(config.OBSTACLE_MODEL_PATH)
    return _obstacle_recognizer


def decode_image(base64_string):
    """Decode base64 image string to OpenCV image."""
    img_data = base64.b64decode(base64_string)
    img = Image.open(BytesIO(img_data))
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


@ml_models_bp.route('/color/detect', methods=['POST'])
@token_required
def detect_color():
    """Detect color (traffic light) from camera image."""
    data = request.get_json()
    image_b64 = data.get('image')
    if not image_b64:
        return jsonify({'error': 'No image provided'}), 400

    try:
        image = decode_image(image_b64)
        classifier = get_color_classifier()
        result = classifier.predict(image)
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@ml_models_bp.route('/line/detect', methods=['POST'])
@token_required
def detect_lines():
    """Detect lane lines from camera image."""
    data = request.get_json()
    image_b64 = data.get('image')
    if not image_b64:
        return jsonify({'error': 'No image provided'}), 400

    try:
        image = decode_image(image_b64)
        detector = get_line_detector()
        lines = detector.detect_lines(image)
        left, right = detector.average_slope_intercept(image, lines)
        angle = detector.get_steering_angle(image, left, right)

        return jsonify({
            'left_line': left,
            'right_line': right,
            'steering_angle': float(angle),
            'num_lines': len(lines)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@ml_models_bp.route('/obstacle/detect', methods=['POST'])
@token_required
def detect_obstacle():
    """Recognize obstacles from camera image."""
    data = request.get_json()
    image_b64 = data.get('image')
    if not image_b64:
        return jsonify({'error': 'No image provided'}), 400

    try:
        image = decode_image(image_b64)
        recognizer = get_obstacle_recognizer()
        result = recognizer.predict(image)
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@ml_models_bp.route('/inference/all', methods=['POST'])
@token_required
def run_all_inference():
    """Run all ML models on a single image."""
    data = request.get_json()
    image_b64 = data.get('image')
    if not image_b64:
        return jsonify({'error': 'No image provided'}), 400

    try:
        image = decode_image(image_b64)
        results = {}

        # Color detection
        classifier = get_color_classifier()
        results['color'] = classifier.predict(image)

        # Line detection
        detector = get_line_detector()
        lines = detector.detect_lines(image)
        left, right = detector.average_slope_intercept(image, lines)
        results['lines'] = {
            'left_line': left,
            'right_line': right,
            'steering_angle': float(detector.get_steering_angle(image, left, right)),
            'num_lines': len(lines)
        }

        # Obstacle detection
        recognizer = get_obstacle_recognizer()
        results['obstacle'] = recognizer.predict(image)

        return jsonify(results)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
