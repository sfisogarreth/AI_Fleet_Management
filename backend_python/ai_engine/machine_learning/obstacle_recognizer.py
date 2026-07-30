"""Enhanced Obstacle recognition with NMS, heuristics, and temporal consistency."""
import cv2
import numpy as np
import time
from sklearn.ensemble import RandomForestClassifier
import joblib
import os

class ObstacleRecognizer:
    """Detects obstacles with NMS, tracking, and heuristic fallback."""

    def __init__(self, model_path=None, confidence_threshold=0.35, nms_threshold=0.3):
        self.model = None
        self.classes = ['robot', 'box', 'vehicle', 'pedestrian', 'unknown']
        self.confidence_threshold = confidence_threshold
        self.nms_threshold = nms_threshold
        self.trained = False
        
        # Temporal tracking
        self._trackers = {}
        self._next_id = 0
        self._max_age = 5  # Frames to keep lost tracks
        
        if model_path and os.path.exists(model_path):
            self.load(model_path)
            self.trained = True
        else:
            self._init_default_model()

    def _init_default_model(self):
        self.model = RandomForestClassifier(n_estimators=100, max_depth=15, random_state=42)
        self.model.classes_ = np.array(self.classes)
        self.trained = False

    def extract_features(self, image_patch, size=(64, 64)):
        """Extract robust HOG-like features with color histograms."""
        resized = cv2.resize(image_patch, size)
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        
        # HOG features using OpenCV
        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        mag, ang = cv2.cartToPolar(gx, gy)
        bins = np.int32(8 * ang / (2 * np.pi))
        hog_hist = np.bincount(bins.ravel(), weights=mag.ravel(), minlength=8)
        hog_hist = hog_hist / (np.sum(hog_hist) + 1e-8)
        
        # Color histogram (HSV)
        hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
        color_hist = cv2.calcHist([hsv], [0, 1], None, [8, 8], [0, 180, 0, 256])
        color_hist = cv2.normalize(color_hist, color_hist).flatten()
        
        # Simple shape stats
        aspect = size[1] / max(size[0], 1)
        area_ratio = np.mean(gray < 128)  # Dark pixel ratio
        
        return np.concatenate([hog_hist, color_hist, [aspect, area_ratio]])

    def _heuristic_classify(self, roi, x, y, w, h, full_image):
        """Advanced heuristic using shape, aspect ratio, and position."""
        aspect = w / max(h, 1)
        area = w * h
        
        # Position: lower in image = closer/larger objects
        img_h, img_w = full_image.shape[:2]
        y_norm = y / img_h
        
        # Color analysis
        mean_color = np.mean(roi, axis=(0, 1))
        color_std = np.std(roi, axis=(0, 1)).mean()
        
        # Decision tree heuristic
        if aspect > 2.0 and area > 3000:
            return 'vehicle', 0.60
        elif aspect < 0.6 and y_norm < 0.7 and area > 2000:
            return 'pedestrian', 0.55
        elif 0.7 <= aspect <= 1.5 and color_std < 40 and area > 2500:
            return 'box', 0.58
        elif 1.0 <= aspect <= 1.8 and color_std > 50 and area > 1500:
            return 'robot', 0.52
        else:
            return 'unknown', 0.30

    def _estimate_distance(self, bbox_height, img_height, focal_length=500, real_height=0.15):
        """Estimate distance in cm using pinhole camera model."""
        if bbox_height <= 0:
            return 999.0
        distance = (focal_length * real_height * img_height) / bbox_height
        return round(distance * 100, 1)  # meters to cm

    def predict(self, image):
        """Detect objects with NMS and temporal tracking."""
        start_time = time.time()
        
        if isinstance(image, str):
            image = cv2.imread(image)
        if image is None:
            return self._empty_result(0.0)
            
        img_h, img_w = image.shape[:2]

        # 1. Multi-scale proposal generation
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (11, 11), 0)
        
        # Adaptive threshold for varying backgrounds
        thresh = cv2.adaptiveThreshold(
            blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV, 21, 5
        )
        
        # Clean up
        kernel = np.ones((5, 5), np.uint8)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
        
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        raw_detections = []
        
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 800:  # Minimum obstacle size
                continue
                
            x, y, w, h = cv2.boundingRect(cnt)
            # Aspect ratio sanity check
            if w / max(h, 1) > 5 or h / max(w, 1) > 5:
                continue
                
            roi = image[y:y+h, x:x+w]
            if roi.size == 0:
                continue
            
            try:
                features = self.extract_features(roi).reshape(1, -1)
                
                if self.trained and hasattr(self.model, 'predict_proba'):
                    proba = self.model.predict_proba(features)[0]
                    pred_idx = np.argmax(proba)
                    confidence = float(proba[pred_idx])
                    if confidence < self.confidence_threshold:
                        continue
                    pred_class = self.classes[pred_idx]
                else:
                    pred_class, confidence = self._heuristic_classify(roi, x, y, w, h, image)
                    if confidence < self.confidence_threshold:
                        continue
                
                distance = self._estimate_distance(h, img_h)
                
                raw_detections.append({
                    'class': pred_class,
                    'confidence': round(confidence, 2),
                    'bounding_box': [int(x), int(y), int(w), int(h)],
                    'distance_cm': distance,
                    'area': int(area)
                })
            except Exception as e:
                continue
        
        # 2. Non-Maximum Suppression
        detections = self._nms(raw_detections)
        
        # 3. Temporal tracking (simple IoU matching)
        detections = self._update_tracks(detections)
        
        if not detections:
            detections.append({
                'class': 'clear',
                'confidence': 1.0,
                'bounding_box': [],
                'distance_cm': 999.0,
                'track_id': None
            })

        processing_time = (time.time() - start_time) * 1000

        return {
            'detections': detections,
            'processing_time_ms': round(processing_time, 2)
        }
    
    def _nms(self, detections):
        """Apply Non-Maximum Suppression to overlapping boxes."""
        if not detections:
            return []
            
        boxes = np.array([d['bounding_box'] for d in detections])
        scores = np.array([d['confidence'] for d in detections])
        
        x1 = boxes[:, 0]
        y1 = boxes[:, 1]
        x2 = boxes[:, 0] + boxes[:, 2]
        y2 = boxes[:, 1] + boxes[:, 3]
        
        areas = (x2 - x1 + 1) * (y2 - y1 + 1)
        order = scores.argsort()[::-1]
        
        keep = []
        while order.size > 0:
            i = order[0]
            keep.append(i)
            
            xx1 = np.maximum(x1[i], x1[order[1:]])
            yy1 = np.maximum(y1[i], y1[order[1:]])
            xx2 = np.minimum(x2[i], x2[order[1:]])
            yy2 = np.minimum(y2[i], y2[order[1:]])
            
            w = np.maximum(0.0, xx2 - xx1 + 1)
            h = np.maximum(0.0, yy2 - yy1 + 1)
            inter = w * h
            
            iou = inter / (areas[i] + areas[order[1:]] - inter)
            inds = np.where(iou <= self.nms_threshold)[0]
            order = order[inds + 1]
            
        return [detections[i] for i in keep]
    
    def _update_tracks(self, detections):
        """Simple temporal tracking using IoU matching."""
        new_tracks = {}
        used_dets = set()
        
        # Match existing tracks
        for tid, (last_box, age) in self._trackers.items():
            best_iou = 0
            best_idx = -1
            for i, det in enumerate(detections):
                if i in used_dets:
                    continue
                iou = self._iou(last_box, det['bounding_box'])
                if iou > best_iou and iou > 0.3:
                    best_iou = iou
                    best_idx = i
            
            if best_idx >= 0:
                detections[best_idx]['track_id'] = tid
                new_tracks[tid] = (detections[best_idx]['bounding_box'], 0)
                used_dets.add(best_idx)
            elif age < self._max_age:
                new_tracks[tid] = (last_box, age + 1)
        
        # Create new tracks for unmatched
        for i, det in enumerate(detections):
            if i not in used_dets:
                det['track_id'] = self._next_id
                new_tracks[self._next_id] = (det['bounding_box'], 0)
                self._next_id += 1
                
        self._trackers = new_tracks
        return detections
    
    @staticmethod
    def _iou(box_a, box_b):
        """Compute IoU between two bounding boxes."""
        if not box_a or not box_b:
            return 0.0
        x1 = max(box_a[0], box_b[0])
        y1 = max(box_a[1], box_b[1])
        x2 = min(box_a[0] + box_a[2], box_b[0] + box_b[2])
        y2 = min(box_a[1] + box_a[3], box_b[1] + box_b[3])
        inter = max(0, x2 - x1) * max(0, y2 - y1)
        area_a = box_a[2] * box_a[3]
        area_b = box_b[2] * box_b[3]
        return inter / (area_a + area_b - inter + 1e-6)
    
    def _empty_result(self, processing_time):
        return {
            'detections': [{
                'class': 'clear',
                'confidence': 1.0,
                'bounding_box': [],
                'distance_cm': 999.0,
                'track_id': None
            }],
            'processing_time_ms': round(processing_time, 2)
        }

    def save(self, path):
        os.makedirs(os.path.dirname(path) if os.path.dirname(path) else '.', exist_ok=True)
        joblib.dump({
            'model': self.model, 
            'classes': self.classes, 
            'trained': self.trained
        }, path)

    def load(self, path):
        data = joblib.load(path)
        self.model = data['model']
        self.classes = data['classes']
        self.trained = data.get('trained', True)


if __name__ == '__main__':
    rec = ObstacleRecognizer()
    print("ObstacleRecognizer initialized with NMS and tracking.")