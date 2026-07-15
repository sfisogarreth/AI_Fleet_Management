"""Line detection module for lane following."""
import cv2
import numpy as np


class LineDetector:
    """Detects lane lines from camera feed using computer vision."""

    def __init__(self, canny_low=50, canny_high=150, hough_threshold=100):
        self.canny_low = canny_low
        self.canny_high = canny_high
        self.hough_threshold = hough_threshold
        self.region_vertices = None

    def set_region_of_interest(self, vertices):
        """Set polygon vertices for region of interest masking."""
        self.region_vertices = np.array(vertices, np.int32)

    def preprocess(self, image):
        """Convert to grayscale and apply Gaussian blur."""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        return blurred

    def detect_edges(self, image):
        """Apply Canny edge detection."""
        preprocessed = self.preprocess(image)
        edges = cv2.Canny(preprocessed, self.canny_low, self.canny_high)
        return edges

    def region_mask(self, image):
        """Apply region of interest mask."""
        if self.region_vertices is None:
            h, w = image.shape[:2]
            self.region_vertices = np.array([
                [(0, h), (w // 2, h // 2), (w, h)]
            ], np.int32)
        mask = np.zeros_like(image)
        cv2.fillPoly(mask, self.region_vertices, 255)
        masked = cv2.bitwise_and(image, mask)
        return masked

    def detect_lines(self, image):
        """Detect lane lines using Hough Transform."""
        edges = self.detect_edges(image)
        masked_edges = self.region_mask(edges)
        lines = cv2.HoughLinesP(
            masked_edges, 1, np.pi / 180,
            threshold=self.hough_threshold,
            minLineLength=40, maxLineGap=5
        )
        return lines if lines is not None else []

    def average_slope_intercept(self, image, lines):
        """Average left and right lane lines."""
        left_lines, right_lines = [], []
        if len(lines) == 0:
            return None, None
        for line in lines:
            x1, y1, x2, y2 = line[0]
            if x2 - x1 == 0:
                continue
            slope = (y2 - y1) / (x2 - x1)
            intercept = y1 - slope * x1
            if slope < 0:
                left_lines.append((slope, intercept))
            else:
                right_lines.append((slope, intercept))

        def avg_line(lines_list, y1, y2):
            if len(lines_list) == 0:
                return None
            avg = np.average(lines_list, axis=0)
            slope, intercept = avg
            x1 = int((y1 - intercept) / slope)
            x2 = int((y2 - intercept) / slope)
            return (x1, int(y1), x2, int(y2))

        h = image.shape[0]
        left = avg_line(left_lines, h, h * 0.6)
        right = avg_line(right_lines, h, h * 0.6)
        return left, right

    def draw_lines(self, image, lines, color=(0, 255, 0), thickness=5):
        """Draw detected lines on image."""
        line_image = np.zeros_like(image)
        if lines is not None:
            for line in lines:
                if line is not None:
                    x1, y1, x2, y2 = line
                    cv2.line(line_image, (x1, y1), (x2, y2), color, thickness)
        return cv2.addWeighted(image, 0.8, line_image, 1.0, 1.0)

    def get_steering_angle(self, image, left_line, right_line):
        """Calculate steering angle based on lane center offset."""
        h, w = image.shape[:2]
        if left_line is None or right_line is None:
            return 0.0
        lx1, _, lx2, _ = left_line
        rx1, _, rx2, _ = right_line
        lane_center = (lx2 + rx2) / 2
        image_center = w / 2
        offset = (lane_center - image_center) / (w / 2)
        angle = offset * 45.0  # max steering angle
        return max(-45.0, min(45.0, angle))


if __name__ == '__main__':
    detector = LineDetector()
    print("LineDetector initialized.")