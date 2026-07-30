"""Enhanced Line detection with bird's-eye view, polynomial fitting, and temporal smoothing."""
import cv2
import numpy as np
import time

class LineDetector:
    """Detects black track lines with perspective correction and polynomial fitting."""

    def __init__(self, threshold_value=100, roi_height_ratio=0.5, 
                 perspective_transform=True, smoothing_factor=0.7):
        self.threshold_value = threshold_value
        self.roi_height_ratio = roi_height_ratio
        self.perspective_transform = perspective_transform
        self.smoothing_factor = smoothing_factor  # EMA factor
        
        # Temporal state for smoothing
        self._prev_center_x = None
        self._prev_poly = None
        self._lost_frames = 0
        self._max_lost = 10
        
        # Perspective transform matrix (bird's eye) — calibrated for typical webcam
        self._M = None
        self._M_inv = None

    def _get_perspective_matrix(self, w, h):
        """Compute bird's-eye transform for a standard forward-facing camera."""
        if self._M is not None:
            return self._M, self._M_inv
            
        src = np.float32([
            [w * 0.1, h * 0.65],   # Bottom left
            [w * 0.9, h * 0.65],   # Bottom right
            [w * 0.65, h * 0.35],  # Top right
            [w * 0.35, h * 0.35]   # Top left
        ])
        dst = np.float32([
            [w * 0.2, h],          # Bottom left
            [w * 0.8, h],          # Bottom right
            [w * 0.8, 0],          # Top right
            [w * 0.2, 0]           # Top left
        ])
        self._M = cv2.getPerspectiveTransform(src, dst)
        self._M_inv = cv2.getPerspectiveTransform(dst, src)
        return self._M, self._M_inv

    def process_frame(self, image):
        """Extracts the black line using hybrid contour + polynomial approach."""
        start_time = time.time()
        h, w = image.shape[:2]
        
        # 1. Preprocessing
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # 2. Optional Bird's Eye Transform
        if self.perspective_transform:
            M, M_inv = self._get_perspective_matrix(w, h)
            warped = cv2.warpPerspective(gray, M, (w, h), flags=cv2.INTER_LINEAR)
        else:
            warped = gray
            M_inv = None
        
        # 3. ROI masking (bottom portion)
        roi_h = int(h * self.roi_height_ratio)
        roi = warped[h - roi_h:h, :]
        
        # 4. Adaptive thresholding for varying lighting
        binary = cv2.adaptiveThreshold(
            roi, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV, 15, 10
        )
        # Also apply simple threshold as fallback blend
        _, binary_simple = cv2.threshold(roi, self.threshold_value, 255, cv2.THRESH_BINARY_INV)
        binary = cv2.bitwise_or(binary, binary_simple)
        
        # 5. Find line using sliding windows (robust to partial occlusion)
        track_center_x, track_center_y, poly_coeffs, confidence = self._sliding_window(
            binary, w, roi_h
        )
        
        # 6. Temporal smoothing
        if track_center_x is not None:
            if self._prev_center_x is not None and self._lost_frames < self._max_lost:
                track_center_x = int(
                    self.smoothing_factor * self._prev_center_x + 
                    (1 - self.smoothing_factor) * track_center_x
                )
            self._prev_center_x = track_center_x
            self._lost_frames = 0
        else:
            self._lost_frames += 1
            if self._lost_frames < self._max_lost and self._prev_center_x is not None:
                track_center_x = self._prev_center_x  # Predict forward
        
        # Map back to original image coordinates if using perspective
        if track_center_x is not None and self.perspective_transform:
            # Point in ROI space
            pt_roi = np.array([[track_center_x, roi_h]], dtype=np.float32)
            # Map to warped full image
            pt_warped = pt_roi + np.array([[0, h - roi_h]])
            # Inverse perspective to original
            pt_orig = cv2.perspectiveTransform(pt_warped.reshape(-1, 1, 2), M_inv)
            track_center_x = int(pt_orig[0][0][0])
            track_center_y = int(pt_orig[0][0][1])
        
        processing_time = (time.time() - start_time) * 1000
        
        return track_center_x, track_center_y, processing_time, confidence, poly_coeffs

    def _sliding_window(self, binary, w, h, nwindows=9, margin=80, minpix=50):
        """Sliding window search with polynomial fitting."""
        # Histogram of bottom half to find starting point
        histogram = np.sum(binary[binary.shape[0]//2:, :], axis=0)
        midpoint = histogram.shape[0] // 2
        
        # Find peak (single line track, so one strong peak)
        leftx_base = np.argmax(histogram[:midpoint])
        rightx_base = np.argmax(histogram[midpoint:]) + midpoint
        
        # Use the stronger peak as line center estimate
        if histogram[leftx_base] > histogram[rightx_base]:
            centerx_base = leftx_base
        else:
            centerx_base = rightx_base
            
        if histogram[centerx_base] < minpix * 2:
            return None, None, None, 0.0
        
        window_height = h // nwindows
        nonzero = binary.nonzero()
        nonzeroy = np.array(nonzero[0])
        nonzerox = np.array(nonzero[1])
        
        centerx_current = centerx_base
        lane_inds = []
        
        for window in range(nwindows):
            win_y_low = h - (window + 1) * window_height
            win_y_high = h - window * window_height
            win_x_low = max(0, centerx_current - margin)
            win_x_high = min(w, centerx_current + margin)
            
            good_inds = (
                (nonzeroy >= win_y_low) & (nonzeroy < win_y_high) &
                (nonzerox >= win_x_low) & (nonzerox < win_x_high)
            ).nonzero()[0]
            
            lane_inds.append(good_inds)
            
            if len(good_inds) > minpix:
                centerx_current = int(np.mean(nonzerox[good_inds]))
        
        lane_inds = np.concatenate(lane_inds)
        
        if len(lane_inds) < minpix:
            return None, None, None, 0.0
            
        x = nonzerox[lane_inds]
        y = nonzeroy[lane_inds]
        
        # Fit 2nd degree polynomial
        try:
            poly = np.polyfit(y, x, 2)
        except np.linalg.LinAlgError:
            return None, None, None, 0.0
        
        # Evaluate at bottom of ROI for steering
        y_eval = h - 1
        center_x = int(np.polyval(poly, y_eval))
        center_y = y_eval
        
        # Confidence based on pixel density vs expected lane area
        confidence = min(1.0, len(lane_inds) / (h * w * 0.05))
        
        return center_x, center_y, poly, confidence

    def get_steering_angle(self, image, track_center_x, poly_coeffs=None):
        """Calculate steering angle with curvature-aware scaling."""
        if track_center_x is None:
            return 0.0
            
        h, w = image.shape[:2]
        image_center_x = w / 2
        
        # Base offset steering
        offset = (track_center_x - image_center_x) / image_center_x
        base_angle = offset * 45.0
        
        # If we have polynomial, add curvature anticipation
        if poly_coeffs is not None and len(poly_coeffs) == 3:
            # 2nd derivative indicates curvature
            curvature = 2 * poly_coeffs[0]
            # Scale curvature contribution by speed factor (assume med speed)
            curve_correction = np.clip(curvature * 500, -15, 15)
            base_angle += curve_correction
        
        return float(np.clip(base_angle, -45.0, 45.0))
    
    def reset(self):
        """Reset temporal state (call when switching cameras or scenes)."""
        self._prev_center_x = None
        self._prev_poly = None
        self._lost_frames = 0


if __name__ == '__main__':
    detector = LineDetector()
    print("LineDetector initialized with polynomial tracking.")