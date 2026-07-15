"""Obstacle recognition using image classification."""
import cv2
import numpy as np
from sklearn.ensemble import RandomForestClassifier
import joblib
import os


class ObstacleRecognizer:
    """Recognizes obstacles (pedestrians, cars, walls, etc.) from camera images."""

    def __init__(self, model_path=None):
        self.model = None
        self.classes = ['clear', 'pedestrian', 'car', 'wall', 'unknown']
        if model_path and os.path.exists(model_path):
            self.load(model_path)
        else:
            self._init_default_model()

    def _init_default_model(self):
        """Initialize a basic untrained model."""
        self.model = RandomForestClassifier(n_estimators=100, random_state=42)

    def extract_features(self, image, size=(64, 64)):
        """Extract HOG-like features from resized image."""
        if isinstance(image, str):
            image = cv2.imread(image)
        resized = cv2.resize(image, size)
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        # Simple gradient histogram
        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        mag, ang = cv2.cartToPolar(gx, gy)
        bins = np.int32(8 * ang / (2 * np.pi))
        hist = np.zeros(8)
        for i in range(8):
            hist[i] = np.sum(mag[bins == i])
        hist = hist / (np.sum(hist) + 1e-8)
        # Add color mean/std
        color_mean = np.mean(resized, axis=(0, 1))
        color_std = np.std(resized, axis=(0, 1))
        features = np.concatenate([hist, color_mean, color_std])
        return features

    def train(self, images, labels):
        """Train the recognizer on labeled obstacle images."""
        X = np.array([self.extract_features(img) for img in images])
        y = np.array(labels)
        self.model.fit(X, y)
        self.classes = list(self.model.classes_)

    def predict(self, image):
        """Predict obstacle class for a single image."""
        features = self.extract_features(image).reshape(1, -1)
        pred = self.model.predict(features)[0]
        proba = self.model.predict_proba(features)[0]
        confidence = np.max(proba)
        return {'class': pred, 'confidence': float(confidence)}

    def save(self, path):
        """Save trained model to disk."""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        joblib.dump({'model': self.model, 'classes': self.classes}, path)

    def load(self, path):
        """Load trained model from disk."""
        data = joblib.load(path)
        self.model = data['model']
        self.classes = data['classes']


if __name__ == '__main__':
    rec = ObstacleRecognizer()
    print("ObstacleRecognizer initialized.")