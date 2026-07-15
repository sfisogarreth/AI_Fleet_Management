"""Color classification module for traffic light / sign detection."""
import cv2
import numpy as np
from sklearn.ensemble import RandomForestClassifier
import joblib
import os


class ColorClassifier:
    """Classifies dominant colors in image regions (e.g. red/yellow/green lights)."""

    def __init__(self, model_path=None):
        self.model = None
        self.classes = ['red', 'yellow', 'green', 'none']
        if model_path and os.path.exists(model_path):
            self.load(model_path)
        else:
            self._init_default_model()

    def _init_default_model(self):
        """Initialize a basic untrained model."""
        self.model = RandomForestClassifier(n_estimators=50, random_state=42)

    def extract_features(self, image):
        """Extract HSV histogram features from image."""
        if isinstance(image, str):
            image = cv2.imread(image)
        image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        h_hist = cv2.calcHist([image], [0], None, [16], [0, 180]).flatten()
        s_hist = cv2.calcHist([image], [1], None, [16], [0, 256]).flatten()
        v_hist = cv2.calcHist([image], [2], None, [16], [0, 256]).flatten()
        features = np.concatenate([h_hist, s_hist, v_hist])
        return features / (np.sum(features) + 1e-8)

    def train(self, images, labels):
        """Train the classifier on labeled color images."""
        X = np.array([self.extract_features(img) for img in images])
        y = np.array(labels)
        self.model.fit(X, y)
        self.classes = list(self.model.classes_)

    def predict(self, image):
        """Predict color class for a single image."""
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
    clf = ColorClassifier()
    print("ColorClassifier initialized.")