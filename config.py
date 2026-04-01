"""
Configuration for CrossPlatCoach.

Contains ball colors, HSV ranges, and platform-specific settings
that work for both web and mobile versions of 8 Ball Pool.
"""

from dataclasses import dataclass
from typing import Tuple, Dict, List


# ─── Ball Color Definitions (RGB for display, HSV for detection) ──────────

# These work for both web and mobile - the ball colors are consistent
BALL_COLORS = {
    0:  {"name": "Cue",     "rgb": (255, 255, 255), "hsv_low": (0, 0, 200),    "hsv_high": (180, 30, 255),  "type": "cue"},
    1:  {"name": "Yellow",  "rgb": (253, 216, 53),  "hsv_low": (20, 100, 100),  "hsv_high": (35, 255, 255),  "type": "solid"},
    2:  {"name": "Blue",    "rgb": (21, 101, 192),  "hsv_low": (100, 100, 50),  "hsv_high": (130, 255, 255), "type": "solid"},
    3:  {"name": "Red",     "rgb": (198, 40, 40),   "hsv_low": (0, 100, 100),   "hsv_high": (10, 255, 255),  "type": "solid"},
    4:  {"name": "Purple",  "rgb": (106, 27, 154),  "hsv_low": (130, 50, 50),   "hsv_high": (160, 255, 255), "type": "solid"},
    5:  {"name": "Orange",  "rgb": (239, 108, 0),   "hsv_low": (5, 100, 100),   "hsv_high": (20, 255, 255),  "type": "solid"},
    6:  {"name": "Green",   "rgb": (46, 125, 50),   "hsv_low": (35, 50, 50),    "hsv_high": (85, 255, 255),  "type": "solid"},
    7:  {"name": "Maroon",  "rgb": (78, 52, 46),    "hsv_low": (0, 50, 20),     "hsv_high": (15, 200, 120),  "type": "solid"},
    8:  {"name": "Black",   "rgb": (20, 20, 20),    "hsv_low": (0, 0, 0),       "hsv_high": (180, 255, 50),  "type": "eight"},
    9:  {"name": "Yellow",  "rgb": (253, 216, 53),  "hsv_low": (20, 100, 100),  "hsv_high": (35, 255, 255),  "type": "stripe"},
    10: {"name": "Blue",    "rgb": (21, 101, 192),  "hsv_low": (100, 100, 50),  "hsv_high": (130, 255, 255), "type": "stripe"},
    11: {"name": "Red",     "rgb": (198, 40, 40),   "hsv_low": (0, 100, 100),   "hsv_high": (10, 255, 255),  "type": "stripe"},
    12: {"name": "Purple",  "rgb": (106, 27, 154),  "hsv_low": (130, 50, 50),   "hsv_high": (160, 255, 255), "type": "stripe"},
    13: {"name": "Orange",  "rgb": (239, 108, 0),   "hsv_low": (5, 100, 100),   "hsv_high": (20, 255, 255),  "type": "stripe"},
    14: {"name": "Green",   "rgb": (46, 125, 50),   "hsv_low": (35, 50, 50),    "hsv_high": (85, 255, 255),  "type": "stripe"},
    15: {"name": "Maroon",  "rgb": (78, 52, 46),    "hsv_low": (0, 50, 20),     "hsv_high": (15, 200, 120),  "type": "stripe"},
}


# ─── Platform-Specific Detection Parameters ────────────────────────────────

@dataclass
class DetectionConfig:
    """Detection parameters for a specific platform."""
    # Ball detection
    ball_min_radius: float
    ball_max_radius: float
    stripe_white_ratio: float

    # Table detection
    table_hsv_low: Tuple[int, int, int]
    table_hsv_high: Tuple[int, int, int]
    table_padding_x: float  # Percentage of table width to exclude (rails)
    table_padding_y: float  # Percentage of table height to exclude

    # Pocket detection
    pocket_offset_x: float  # Percentage of table width for pocket offset
    pocket_offset_y: float  # Percentage of table height for pocket offset
    pocket_radius_multiplier: float

    # Capture
    detection_scale: float
    capture_interval_ms: int


# Web version (Miniclip browser game)
WEB_CONFIG = DetectionConfig(
    ball_min_radius=8.0,
    ball_max_radius=25.0,
    stripe_white_ratio=0.30,
    table_hsv_low=(35, 60, 40),
    table_hsv_high=(85, 255, 200),
    table_padding_x=0.04,
    table_padding_y=0.06,
    pocket_offset_x=0.02,
    pocket_offset_y=0.02,
    pocket_radius_multiplier=1.5,
    detection_scale=0.5,
    capture_interval_ms=100,
)


# Mobile version (Android app, mirrored via scrcpy)
MOBILE_CONFIG = DetectionConfig(
    ball_min_radius=10.0,  # Slightly larger due to scaling
    ball_max_radius=30.0,
    stripe_white_ratio=0.28,  # Adjusted for mobile rendering
    table_hsv_low=(35, 50, 50),  # Wider range for varying lighting
    table_hsv_high=(90, 255, 220),
    table_padding_x=0.03,  # Less padding on mobile
    table_padding_y=0.05,
    pocket_offset_x=0.015,
    pocket_offset_y=0.015,
    pocket_radius_multiplier=1.6,
    detection_scale=0.6,  # Less downscaling on mobile
    capture_interval_ms=150,  # Slightly slower on mobile
)


def get_config(platform: str) -> DetectionConfig:
    """Get detection config for a platform."""
    if platform == 'mobile':
        return MOBILE_CONFIG
    return WEB_CONFIG


# ─── Helper Functions ───────────────────────────────────────────────────────

def rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    """Convert RGB tuple to hex color string."""
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def get_ball_color_name(number: int) -> str:
    """Get the color name for a ball number."""
    return BALL_COLORS.get(number, {}).get("name", "unknown")


def get_ball_type(number: int) -> str:
    """Get the ball type for a ball number."""
    return BALL_COLORS.get(number, {}).get("type", "unknown")


def is_cue_ball(number: int) -> bool:
    """Check if ball number is the cue ball."""
    return number == 0


def is_eight_ball(number: int) -> bool:
    """Check if ball number is the eight ball."""
    return number == 8


def is_solid(number: int) -> bool:
    """Check if ball number is a solid (1-7)."""
    return 1 <= number <= 7


def is_stripe(number: int) -> bool:
    """Check if ball number is a stripe (9-15)."""
    return 9 <= number <= 15
