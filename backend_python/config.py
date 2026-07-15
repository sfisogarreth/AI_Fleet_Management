"""Backend configuration for AI Self-Driving Car Project."""
import os

# Flask App Config
DEBUG = os.environ.get('DEBUG', 'True').lower() == 'true'
SECRET_KEY = os.environ.get('SECRET_KEY', 'your-secret-key-change-in-production')
SQLALCHEMY_DATABASE_URI = os.environ.get(
    'DATABASE_URL',
    'sqlite:///self_driving_car.db'
)
SQLALCHEMY_TRACK_MODIFICATIONS = False

# Serial Communication
SERIAL_PORT = os.environ.get('SERIAL_PORT', 'COM3')
SERIAL_BAUDRATE = int(os.environ.get('SERIAL_BAUDRATE', '115200'))
SERIAL_TIMEOUT = float(os.environ.get('SERIAL_TIMEOUT', '1.0'))

# WebSocket
WS_HOST = os.environ.get('WS_HOST', '0.0.0.0')
WS_PORT = int(os.environ.get('WS_PORT', '8765'))

# ML Model Paths
MODEL_DIR = os.path.join(os.path.dirname(__file__), '..', 'ml_training', 'models')
COLOR_MODEL_PATH = os.path.join(MODEL_DIR, 'color_classifier.pkl')
LINE_MODEL_PATH = os.path.join(MODEL_DIR, 'line_detector.pkl')
OBSTACLE_MODEL_PATH = os.path.join(MODEL_DIR, 'obstacle_recognizer.pkl')
DQN_MODEL_PATH = os.path.join(MODEL_DIR, 'dqn_agent.pt')

# Sensor Thresholds
OBSTACLE_DISTANCE_THRESHOLD = 30.0  # cm
LINE_DETECTION_THRESHOLD = 127
COLOR_CONFIDENCE_THRESHOLD = 0.75

# Car Control
MAX_SPEED = 100
MIN_SPEED = 0
TURN_ANGLE_MAX = 45