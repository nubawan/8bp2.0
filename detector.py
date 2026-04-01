"""
Ball and Table Detection for CrossPlatCoach.

A simplified detector that works for both web and mobile versions.
Uses OpenCV for computer vision tasks.
"""

import cv2
import numpy as np
from typing import List, Optional, Tuple
from config import (
    BALL_COLORS, DetectionConfig, get_config,
    get_ball_color_name, get_ball_type, is_cue_ball
)


class SimpleBall:
    """Simple ball representation for the coach."""
    def __init__(self, number: int, x: float, y: float, radius: float):
        self.number = number
        self.pos = (x, y)
        self.radius = radius
        self.color_name = get_ball_color_name(number)
        self.ball_type = get_ball_type(number)


class SimplePocket:
    """Simple pocket representation."""
    def __init__(self, x: float, y: float, pocket_type: str = "corner", radius: float = 20.0):
        self.pos = (x, y)
        self.pocket_type = pocket_type
        self.radius = radius


class SimpleTable:
    """Simple table region representation."""
    def __init__(self, x: int, y: int, width: int, height: int):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.center = (x + width / 2, y + height / 2)
        self.pockets: List[SimplePocket] = []


class PoolDetector:
    """
    Simplified pool detector for CrossPlatCoach.
    Detects table, balls, and pockets for both web and mobile.
    """

    def __init__(self, platform: str = 'web'):
        """
        Initialize detector for a specific platform.

        Args:
            platform: 'web' or 'mobile'
        """
        self.platform = platform
        self.config = get_config(platform)
        self.table: Optional[SimpleTable] = None
        self.is_calibrated = False

        # Pre-compute HSV ranges as numpy arrays
        self._hsv_ranges = {}
        for ball_id, info in BALL_COLORS.items():
            low = np.array(info["hsv_low"], dtype=np.uint8)
            high = np.array(info["hsv_high"], dtype=np.uint8)
            self._hsv_ranges[ball_id] = (low, high)

    def set_platform(self, platform: str):
        """Switch platform and update config."""
        self.platform = platform
        self.config = get_config(platform)

    def detect_table(self, image: np.ndarray) -> Optional[SimpleTable]:
        """
        Detect the green pool table in the image.

        Args:
            image: BGR image from screen capture

        Returns:
            SimpleTable if detected, None otherwise
        """
        # Validate input image
        if image is None or image.size == 0:
            return None
        if len(image.shape) < 2 or image.shape[0] == 0 or image.shape[1] == 0:
            return None

        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

        # Try multiple HSV ranges for green (ordered by specificity)
        green_ranges = [
            # Default config range
            (self.config.table_hsv_low, self.config.table_hsv_high),
            # Wider range for mobile
            ((30, 40, 40), (95, 255, 230)),
            # Very permissive range - catch all greens
            ((20, 20, 20), (100, 255, 255)),
        ]

        contours = None
        for low, high in green_ranges:
            mask = cv2.inRange(hsv, np.array(low), np.array(high))

            # Clean up noise - less aggressive for first attempts
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)

            # Find contours
            cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            if cnts:
                # Find the largest contour
                largest = max(cnts, key=cv2.contourArea)
                area = cv2.contourArea(largest)

                # Minimum area threshold (at least 10% of image)
                min_area = image.shape[0] * image.shape[1] * 0.10
                if area > min_area:
                    contours = cnts
                    break

        if not contours:
            return None

        largest = max(contours, key=cv2.contourArea)

        # Get bounding rect
        x, y, w, h = cv2.boundingRect(largest)

        # Validate aspect ratio (pool table is roughly 2:1 for web, varies for mobile)
        aspect = w / h if h > 0 else 0

        # For web: expect ~2:1 (1.5 to 2.5)
        # For mobile: can vary widely due to scrcpy scaling and device orientation
        if self.platform == 'web':
            if aspect < 1.5 or aspect > 2.5:
                # Try next largest contour
                sorted_contours = sorted(contours, key=cv2.contourArea, reverse=True)
                for contour in sorted_contours[1:5]:
                    cx, cy, cw, ch = cv2.boundingRect(contour)
                    ca = cw / ch if ch > 0 else 0
                    if 1.5 < ca < 2.5:
                        x, y, w, h = cx, cy, cw, ch
                        break

        # Shrink to playing area (remove rails) - less aggressive for mobile
        shrink_factor_x = self.config.table_padding_x * 0.5  # Use half the padding
        shrink_factor_y = self.config.table_padding_y * 0.5
        shrink_x = int(w * shrink_factor_x)
        shrink_y = int(h * shrink_factor_y)
        x += shrink_x
        y += shrink_y
        w -= 2 * shrink_x
        h -= 2 * shrink_y

        # Minimum size validation - more permissive for mobile
        if self.platform == 'web':
            min_width, min_height = 300, 150
        else:
            # Mobile - much more permissive since screens vary
            min_width, min_height = 150, 100

        if w < min_width or h < min_height:
            return None

        table = SimpleTable(x, y, w, h)

        # Auto-detect pockets
        self._detect_pockets(table, image)

        self.table = table
        self.is_calibrated = True

        return table

    def _detect_pockets(self, table: SimpleTable, image: np.ndarray):
        """Auto-detect pocket positions based on table geometry."""
        x, y = table.x, table.y
        w, h = table.width, table.height

        # Standard 6-pocket positions
        offset_x = int(w * self.config.pocket_offset_x)
        offset_y = int(h * self.config.pocket_offset_y)

        pocket_positions = [
            (x + offset_x, y + offset_y, "corner"),              # Top-left
            (x + w // 2, y + int(h * 0.01), "side"),             # Top-center
            (x + w - offset_x, y + offset_y, "corner"),          # Top-right
            (x + offset_x, y + h - offset_y, "corner"),          # Bottom-left
            (x + w // 2, y + h - int(h * 0.01), "side"),         # Bottom-center
            (x + w - offset_x, y + h - offset_y, "corner"),      # Bottom-right
        ]

        table.pockets = [
            SimplePocket(px, py, ptype, self.config.ball_min_radius * self.config.pocket_radius_multiplier)
            for px, py, ptype in pocket_positions
        ]

    def detect_balls(self, image: np.ndarray) -> List[SimpleBall]:
        """
        Detect all balls on the pool table.

        Args:
            image: BGR image from screen capture

        Returns:
            List of SimpleBall objects
        """
        if not self.is_calibrated or self.table is None:
            return []

        # Extract table region
        # Clamp coordinates to image bounds
        y1 = max(0, min(self.table.y, image.shape[0] - 1))
        y2 = max(0, min(self.table.y + self.table.height, image.shape[0]))
        x1 = max(0, min(self.table.x, image.shape[1] - 1))
        x2 = max(0, min(self.table.x + self.table.width, image.shape[1]))

        if y2 <= y1 or x2 <= x1:
            return []  # Invalid table region

        table_img = image[y1:y2, x1:x2]

        detected_balls = []

        # Detect cue ball first (white)
        cue_ball = self._detect_cue_ball(table_img)
        if cue_ball:
            # Convert to full image coordinates (use actual clamped coordinates)
            cue_ball.pos = (cue_ball.pos[0] + x1, cue_ball.pos[1] + y1)
            detected_balls.append(cue_ball)

        # Detect colored balls
        for ball_id in range(1, 16):
            ball_info = BALL_COLORS[ball_id]
            hsv_low, hsv_high = self._hsv_ranges[ball_id]

            balls = self._detect_color_balls(table_img, hsv_low, hsv_high, ball_info, ball_id)

            # Convert positions to full image coordinates
            for ball in balls:
                ball.pos = (ball.pos[0] + x1, ball.pos[1] + y1)
                detected_balls.append(ball)

        # Deduplicate nearby detections
        detected_balls = self._deduplicate_balls(detected_balls)

        return detected_balls

    def _detect_cue_ball(self, table_img: np.ndarray) -> Optional[SimpleBall]:
        """Detect the white cue ball."""
        hsv = cv2.cvtColor(table_img, cv2.COLOR_BGR2HSV)

        # White ball mask - wider range for scrcpy
        # Very low saturation, high value
        mask = cv2.inRange(hsv,
                           np.array([0, 0, 180], dtype=np.uint8),  # Lowered from 200
                           np.array([180, 50, 255], dtype=np.uint8))  # Increased saturation tolerance

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        circles = self._find_circles_in_mask(mask)
        if circles is None:
            # Try even wider range as fallback
            mask_fallback = cv2.inRange(hsv,
                                       np.array([0, 0, 150], dtype=np.uint8),
                                       np.array([180, 60, 255], dtype=np.uint8))
            circles = self._find_circles_in_mask(mask_fallback)

        if circles is None:
            return None

        # Filter and find best cue ball candidate
        best = None
        for (cx, cy, r) in circles:
            r = int(round(r))
            cx_i = int(round(cx))
            cy_i = int(round(cy))

            if not (self.config.ball_min_radius <= r <= self.config.ball_max_radius):
                continue

            # Prefer larger detections
            if best is None or r > best[2]:
                best = (cx_i, cy_i, r)

        if best:
            return SimpleBall(0, best[0], best[1], best[2])
        return None

    def _detect_color_balls(self, table_img: np.ndarray, hsv_low: np.ndarray,
                             hsv_high: np.ndarray, ball_info: dict, ball_id: int) -> List[SimpleBall]:
        """Detect balls of a specific color."""
        hsv = cv2.cvtColor(table_img, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, hsv_low, hsv_high)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)

        circles = self._find_circles_in_mask(mask)
        if circles is None:
            return []

        balls = []
        for (cx, cy, r) in circles:
            r = int(round(r))
            cx_i = int(round(cx))
            cy_i = int(round(cy))

            if not (self.config.ball_min_radius <= r <= self.config.ball_max_radius):
                continue

            # Check for stripe (white band)
            is_stripe = self._check_if_stripe(table_img, cx_i, cy_i, r)

            # Adjust ball number based on stripe detection
            actual_number = ball_id
            actual_type = ball_info["type"]

            if ball_id <= 7 and is_stripe:
                actual_number = ball_id + 8
                actual_type = "stripe"
            elif ball_id >= 9 and not is_stripe:
                actual_number = ball_id - 8
                actual_type = "solid"

            balls.append(SimpleBall(actual_number, cx_i, cy_i, r))

        return balls

    def _find_circles_in_mask(self, mask: np.ndarray) -> Optional[np.ndarray]:
        """Find circular regions in a binary mask."""
        # Try contours first for cleaner detection
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        candidates = []

        min_area = np.pi * (self.config.ball_min_radius ** 2) * 0.3  # Lowered threshold
        for c in cnts:
            area = cv2.contourArea(c)
            if area < min_area:
                continue

            peri = cv2.arcLength(c, True)
            if peri <= 0:
                continue

            circularity = 4 * np.pi * (area / (peri * peri))
            if circularity < 0.5:  # Relaxed from 0.7
                continue

            (cx, cy), radius = cv2.minEnclosingCircle(c)
            if self.config.ball_min_radius - 3 <= radius <= self.config.ball_max_radius + 5:
                candidates.append((cx, cy, radius))

        if candidates:
            return np.array(candidates)

        # Fallback to HoughCircles with parameters based on 8-ball-pool-bot
        gray = mask
        # They use: minDist=13, param1=300, param2=10, minRadius=10, maxRadius=13
        # We scale based on our config
        min_dist = int(self.config.ball_min_radius * 1.2)
        min_r = int(self.config.ball_min_radius - 3)
        max_r = int(self.config.ball_max_radius + 2)

        circles = cv2.HoughCircles(
            gray, cv2.HOUGH_GRADIENT, dp=1,
            minDist=min_dist,
            param1=200,  # Higher for fewer false positives
            param2=12,   # Lower threshold
            minRadius=min_r,
            maxRadius=max_r
        )

        if circles is None:
            # More relaxed fallback
            circles = cv2.HoughCircles(
                gray, cv2.HOUGH_GRADIENT, dp=1.5,
                minDist=int(min_dist * 0.8),
                param1=100,
                param2=8,
                minRadius=max(min_r - 2, 5),
                maxRadius=max_r + 5
            )

        return circles[0] if circles is not None else None

    def _check_if_stripe(self, image: np.ndarray, cx: int, cy: int, radius: float) -> bool:
        """Check if a ball is a stripe by looking for white band."""
        r = int(round(radius))
        cx_i = int(round(cx))
        cy_i = int(round(cy))

        x1 = max(0, cx_i - r)
        y1 = max(0, cy_i - r)
        x2 = min(image.shape[1], cx_i + r)
        y2 = min(image.shape[0], cy_i + r)

        if x2 <= x1 or y2 <= y1:
            return False

        roi = image[y1:y2, x1:x2].copy()
        if roi.size == 0:
            return False

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

        # White mask within ball area
        white_mask = cv2.inRange(hsv,
                                  np.array([0, 0, 200], dtype=np.uint8),
                                  np.array([180, 40, 255], dtype=np.uint8))

        # Create circular mask
        ball_mask = np.zeros_like(white_mask)
        center_x = roi.shape[1] // 2
        center_y = roi.shape[0] // 2
        r_clamped = min(r, center_x, center_y)
        if r_clamped <= 0:
            return False

        cv2.circle(ball_mask, (center_x, center_y), r_clamped, 255, -1)

        # Count white pixels
        white_in_ball = cv2.bitwise_and(white_mask, ball_mask)
        total_ball_pixels = cv2.countNonZero(ball_mask)
        white_pixels = cv2.countNonZero(white_in_ball)

        if total_ball_pixels == 0:
            return False

        white_ratio = white_pixels / total_ball_pixels
        return white_ratio > self.config.stripe_white_ratio

    def _deduplicate_balls(self, balls: List[SimpleBall]) -> List[SimpleBall]:
        """Remove duplicate ball detections using clustering."""
        if not balls:
            return []

        # Sort by radius (largest first) - larger detections are usually more accurate
        balls_sorted = sorted(balls, key=lambda b: b.radius, reverse=True)

        kept: List[SimpleBall] = []
        for b in balls_sorted:
            bx, by = b.pos
            keep = True
            for k in kept:
                kx, ky = k.pos
                dist = np.hypot(bx - kx, by - ky)
                # More aggressive deduplication - use ball diameter as threshold
                min_dist = max(10, 0.8 * (b.radius + k.radius))
                if dist < min_dist:
                    keep = False
                    break
            if keep:
                kept.append(b)

        return kept


# ─── Utility Functions ─────────────────────────────────────────────────────

def draw_detections(image: np.ndarray, table: SimpleTable, balls: List[SimpleBall]) -> np.ndarray:
    """Draw detected elements on image for debugging."""
    debug = image.copy()

    # Draw table
    if table:
        cv2.rectangle(debug, (table.x, table.y),
                     (table.x + table.width, table.y + table.height), (0, 255, 0), 2)

        # Draw pockets
        for pocket in table.pockets:
            px, py = int(pocket.pos[0]), int(pocket.pos[1])
            cv2.circle(debug, (px, py), int(pocket.radius), (0, 0, 255), 2)

    # Draw balls
    for ball in balls:
        bx, by = int(ball.pos[0]), int(ball.pos[1])
        br = int(ball.radius)

        cfg_color = BALL_COLORS.get(ball.number, {}).get("rgb", (200, 200, 200))
        bgr_color = (int(cfg_color[2]), int(cfg_color[1]), int(cfg_color[0]))
        cv2.circle(debug, (bx, by), br, bgr_color, -1)

        # Ball number
        cv2.putText(debug, str(ball.number), (bx - 6, by + 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 1, cv2.LINE_AA)

        # Cue ball highlight
        if is_cue_ball(ball.number):
            cv2.circle(debug, (bx, by), br + 3, (255, 255, 0), 2)

    return debug
