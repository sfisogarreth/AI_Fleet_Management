"""Enhanced Traffic Signal Recognition with shape validation and noise robustness."""
import cv2
import numpy as np
import time

class ColorClassifier:
    """Detects Red, Yellow, and Green traffic signals with shape validation."""

    def __init__(self, min_circularity=0.6, min_area_ratio=0.001):
        self.classes = ['red', 'yellow', 'green', 'none']
        self.min_circularity = min_circularity  # Filter non-circular blobs
        self.min_area_ratio = min_area_ratio    # Min % of image area
        
        # Calibrated HSV ranges with wider coverage for real-world variance
        self.color_ranges = {
            'red': [
                (np.array([0, 100, 50]), np.array([12, 255, 255])),
                (np.array([168, 100, 50]), np.array([180, 255, 255]))
            ],
            'yellow': [
                (np.array([18, 80, 80]), np.array([38, 255, 255]))
            ],
            'green': [
                (np.array([38, 80, 50]), np.array([92, 255, 255]))
            ]
        }
        # Morphological kernels
        self.kernel_open = np.ones((5, 5), np.uint8)
        self.kernel_close = np.ones((9, 9), np.uint8)

    def predict(self, image):
        """Predicts the active traffic light color with bounding box and shape confidence."""
        start_time = time.time()
        
        if isinstance(image, str):
            image = cv2.imread(image)
        if image is None:
            return self._empty_result(0.0)
            
        # Lighting normalization
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        normalized = cv2.merge([l, a, b])
        image_norm = cv2.cvtColor(normalized, cv2.COLOR_LAB2BGR)
        
        hsv = cv2.cvtColor(image_norm, cv2.COLOR_BGR2HSV)
        total_pixels = image.shape[0] * image.shape[1]
        
        best_detection = None
        best_score = 0.0
        
        for color, ranges in self.color_ranges.items():
            # Build combined mask
            mask = np.zeros(hsv.shape[:2], dtype=np.uint8)
            for (lower, upper) in ranges:
                mask = cv2.bitwise_or(mask, cv2.inRange(hsv, lower, upper))
            
            # Denoise: remove small specks, fill holes
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.kernel_open)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.kernel_close)
            
            # Find connected components and score by circularity
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area < total_pixels * self.min_area_ratio:
                    continue
                    
                perimeter = cv2.arcLength(cnt, True)
                if perimeter == 0:
                    continue
                    
                circularity = 4 * np.pi * area / (perimeter ** 2)
                if circularity < self.min_circularity:
                    continue
                
                # Combined score: pixel density * circularity
                pixel_count = cv2.countNonZero(mask)
                density_score = min(1.0, pixel_count / (total_pixels * 0.05))
                score = density_score * circularity
                
                if score > best_score:
                    best_score = score
                    x, y, w, h = cv2.boundingRect(cnt)
                    best_detection = {
                        'class': color,
                        'confidence': round(float(score), 2),
                        'bounding_box': [int(x), int(y), int(w), int(h)],
                        'circularity': round(circularity, 2),
                        'pixel_count': int(pixel_count)
                    }
        
        processing_time = (time.time() - start_time) * 1000
        
        if best_detection:
            best_detection['processing_time_ms'] = round(processing_time, 2)
            return best_detection
            
        return self._empty_result(processing_time)
    
    def _empty_result(self, processing_time):
        return {
            'class': 'none',
            'confidence': 1.0,
            'bounding_box': [],
            'circularity': 0.0,
            'pixel_count': 0,
            'processing_time_ms': round(processing_time, 2)
        }


if __name__ == '__main__':
    import sys
    classifier = ColorClassifier()
    print("ColorClassifier initialized with shape validation.")