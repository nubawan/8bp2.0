"""
Pool Coach - Shot Prediction and Trajectory Analysis.

Cross-platform module for calculating and visualizing:
- Cue ball trajectory to target
- Ghost ball position (where cue needs to hit)
- Target ball deflection trajectory toward pocket
- Cut angle and difficulty assessment
"""

import math
import numpy as np
from typing import Tuple, List, Optional, Dict, Any
from dataclasses import dataclass


@dataclass
class Ball:
    """Represents a detected ball on the table."""
    number: int  # 0=cue, 1-7=solids, 8=eight, 9-15=stripes
    pos: Tuple[float, float]  # (x, y) in screen coordinates
    radius: float
    color_name: str = "unknown"
    ball_type: str = "unknown"  # "cue", "solid", "stripe", "eight"

    @property
    def is_cue(self) -> bool:
        return self.number == 0

    @property
    def is_eight(self) -> bool:
        return self.number == 8

    @property
    def is_solid(self) -> bool:
        return 1 <= self.number <= 7

    @property
    def is_stripe(self) -> bool:
        return 9 <= self.number <= 15


@dataclass
class Pocket:
    """Represents a pocket position on the table."""
    pos: Tuple[float, float]
    pocket_type: str = "corner"  # "corner" or "side"
    radius: float = 20.0


@dataclass
class TableRegion:
    """Detected table bounding box and geometry."""
    x: int
    y: int
    width: int
    height: int
    center: Tuple[float, float]
    pockets: List[Pocket] = None

    def __post_init__(self):
        if self.pockets is None:
            self.pockets = []


class Vector2:
    """Simple 2D vector class for geometric calculations."""

    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y

    def __add__(self, other):
        return Vector2(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        return Vector2(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float):
        return Vector2(self.x * scalar, self.y * scalar)

    def __truediv__(self, scalar: float):
        return Vector2(self.x / scalar, self.y / scalar)

    def length(self) -> float:
        return math.sqrt(self.x ** 2 + self.y ** 2)

    def normalize(self):
        l = self.length()
        if l < 0.0001:
            return Vector2(0, 0)
        return Vector2(self.x / l, self.y / l)

    def dot(self, other) -> float:
        return self.x * other.x + self.y * other.y

    def to_tuple(self) -> Tuple[float, float]:
        return (self.x, self.y)

    def distance_to(self, other) -> float:
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)


@dataclass
class ShotTrajectory:
    """Represents a complete shot trajectory prediction."""
    cue_ball_pos: Optional[Vector2] = None
    target_ball: Optional[Ball] = None
    ghost_ball_pos: Optional[Vector2] = None
    target_pocket: Optional[Pocket] = None
    cut_angle: float = 0.0
    aim_direction: Vector2 = Vector2(0, 0)
    deflection_direction: Vector2 = Vector2(0, 0)
    is_valid: bool = False
    difficulty: str = "easy"  # easy, medium, hard, impossible
    shot_type: str = "direct"  # direct, bank, safety

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'cue_ball_pos': self.cue_ball_pos.to_tuple() if self.cue_ball_pos else None,
            'target_ball_number': self.target_ball.number if self.target_ball else None,
            'target_ball_pos': self.target_ball.pos if self.target_ball else None,
            'ghost_ball_pos': self.ghost_ball_pos.to_tuple() if self.ghost_ball_pos else None,
            'target_pocket_pos': self.target_pocket.pos if self.target_pocket else None,
            'cut_angle': self.cut_angle,
            'difficulty': self.difficulty,
            'shot_type': self.shot_type,
            'is_valid': self.is_valid
        }


class PoolCoach:
    """
    Main coach class for shot prediction and trajectory visualization.
    Works with both web and mobile versions of 8 Ball Pool.
    """

    # Platform-specific settings
    PLATFORM_SETTINGS = {
        'web': {
            'ball_radius': 13.0,
            'table_padding': 0.04,
            'pocket_offset': 0.02,
        },
        'mobile': {
            'ball_radius': 15.0,  # Larger on mobile
            'table_padding': 0.03,
            'pocket_offset': 0.015,
        }
    }

    def __init__(self, platform: str = 'web'):
        """
        Initialize the coach for a specific platform.

        Args:
            platform: 'web' or 'mobile'
        """
        self.platform = platform
        self.settings = self.PLATFORM_SETTINGS.get(platform, self.PLATFORM_SETTINGS['web'])
        self.ball_radius = self.settings['ball_radius']

        self.current_trajectory: Optional[ShotTrajectory] = None
        self.mouse_pos: Vector2 = Vector2(0, 0)

    def set_platform(self, platform: str):
        """Switch platform and update settings."""
        self.platform = platform
        self.settings = self.PLATFORM_SETTINGS.get(platform, self.PLATFORM_SETTINGS['web'])
        self.ball_radius = self.settings['ball_radius']

    def update_mouse_position(self, x: float, y: float):
        """Update current mouse/aim position."""
        self.mouse_pos = Vector2(x, y)

    def calculate_shot_prediction(
        self,
        cue_ball: Ball,
        target_balls: List[Ball],
        pockets: List[Pocket],
        aim_pos: Optional[Tuple[float, float]] = None
    ) -> Optional[ShotTrajectory]:
        """
        Calculate the shot prediction based on current aim direction.

        Args:
            cue_ball: The cue ball position
            target_balls: List of all balls on table
            pockets: List of all pockets
            aim_pos: Optional aim position (mouse, touch, etc.)

        Returns:
            ShotTrajectory object with prediction data
        """
        if not cue_ball:
            return None

        if aim_pos:
            self.mouse_pos = Vector2(*aim_pos)

        cue_pos = Vector2(*cue_ball.pos)

        # Calculate aim direction
        aim_dir = (self.mouse_pos - cue_pos).normalize()
        self.current_trajectory = ShotTrajectory()
        self.current_trajectory.aim_direction = aim_dir

        # Find first collision
        hit_ball = self._find_first_collision(cue_pos, aim_dir, target_balls, cue_ball)

        if not hit_ball:
            self.current_trajectory.is_valid = False
            return self.current_trajectory

        # Calculate ghost ball position
        target_pos = Vector2(*hit_ball.pos)
        ball_to_cue = (cue_pos - target_pos).normalize()
        ghost_pos = target_pos - ball_to_cue * (self.ball_radius * 2)

        # Calculate deflection direction
        deflection_dir = ball_to_cue

        # Calculate cut angle
        cue_to_target = (target_pos - cue_pos).normalize()
        cut_angle = self._calculate_cut_angle(aim_dir, cue_to_target)

        # Find best pocket
        best_pocket = self._find_best_pocket(target_pos, pockets, deflection_dir)

        # Assess difficulty
        difficulty = self._assess_difficulty(cut_angle, cue_pos.distance_to(ghost_pos))

        self.current_trajectory.cue_ball_pos = cue_pos
        self.current_trajectory.target_ball = hit_ball
        self.current_trajectory.ghost_ball_pos = ghost_pos
        self.current_trajectory.target_pocket = best_pocket
        self.current_trajectory.cut_angle = cut_angle
        self.current_trajectory.deflection_direction = deflection_dir
        self.current_trajectory.is_valid = True
        self.current_trajectory.difficulty = difficulty

        return self.current_trajectory

    def _find_first_collision(
        self,
        cue_pos: Vector2,
        aim_dir: Vector2,
        balls: List[Ball],
        cue_ball: Ball
    ) -> Optional[Ball]:
        """Find the first ball that will be hit along the aim line."""
        closest_ball = None
        closest_dist = float('inf')

        for ball in balls:
            if ball.number == cue_ball.number:
                continue

            ball_pos = Vector2(*ball.pos)
            cue_to_ball = ball_pos - cue_pos
            projection = cue_to_ball.dot(aim_dir)

            if projection <= 0:
                continue

            closest_point = cue_pos + aim_dir * projection
            dist_to_line = closest_point.distance_to(ball_pos)

            hit_dist = self.ball_radius * 2

            if dist_to_line < hit_dist:
                offset = math.sqrt(max(0, hit_dist ** 2 - dist_to_line ** 2))
                collision_dist = projection - offset

                if collision_dist < closest_dist and collision_dist > 0:
                    closest_dist = collision_dist
                    closest_ball = ball

        return closest_ball

    def _find_best_pocket(
        self,
        ball_pos: Vector2,
        pockets: List[Pocket],
        deflection_dir: Vector2
    ) -> Optional[Pocket]:
        """Find the best pocket for a ball given its deflection direction."""
        if not pockets:
            return None

        best_pocket = None
        best_score = float('inf')

        for pocket in pockets:
            pocket_pos = Vector2(*pocket.pos)
            ball_to_pocket = (pocket_pos - ball_pos).normalize()

            alignment = 1 - deflection_dir.dot(ball_to_pocket)
            distance = ball_pos.distance_to(pocket_pos)

            score = alignment * 100 + distance * 0.1

            if score < best_score:
                best_score = score
                best_pocket = pocket

        return best_pocket

    def _calculate_cut_angle(self, aim_dir: Vector2, target_dir: Vector2) -> float:
        """Calculate cut angle between aim direction and target direction."""
        dot = max(-1, min(1, aim_dir.dot(target_dir)))
        return math.degrees(math.acos(dot))

    def _assess_difficulty(self, cut_angle: float, distance: float) -> str:
        """Assess shot difficulty."""
        if cut_angle > 70:
            return "impossible"
        elif cut_angle > 45:
            return "hard"
        elif cut_angle > 25 or distance > 400:
            return "medium"
        else:
            return "easy"

    def get_trajectory_segments(self) -> List[Tuple[Tuple[float, float], Tuple[float, float], str]]:
        """
        Get line segments for drawing the trajectory visualization.

        Returns list of ((x1, y1), (x2, y2), color) tuples.
        """
        if not self.current_trajectory or not self.current_trajectory.is_valid:
            return []

        segments = []
        traj = self.current_trajectory

        # Cue ball to ghost ball (aim line) - RED
        if traj.cue_ball_pos and traj.ghost_ball_pos:
            segments.append((
                traj.cue_ball_pos.to_tuple(),
                traj.ghost_ball_pos.to_tuple(),
                '#ff0000'
            ))

        # Ghost ball to target ball center - YELLOW
        if traj.ghost_ball_pos and traj.target_ball:
            segments.append((
                traj.ghost_ball_pos.to_tuple(),
                traj.target_ball.pos,
                '#ffff00'
            ))

        # Target ball deflection line (toward pocket) - GREEN
        if traj.target_ball and traj.target_pocket:
            ball_pos = Vector2(*traj.target_ball.pos)
            pocket_pos = Vector2(*traj.target_pocket.pos)
            direction = (pocket_pos - ball_pos).normalize()

            # Extend line past pocket
            extended = ball_pos + direction * 500
            segments.append((
                traj.target_ball.pos,
                extended.to_tuple(),
                '#00ff00'
            ))

        return segments

    def get_circles(self) -> List[Tuple[Tuple[float, float], float, str, int]]:
        """
        Get circles for drawing (ghost ball, highlights).

        Returns list of ((x, y), radius, color, width) tuples.
        width = -1 for filled, >= 0 for outline
        """
        if not self.current_trajectory or not self.current_trajectory.is_valid:
            return []

        circles = []
        traj = self.current_trajectory

        # Ghost ball position - CYAN outline
        if traj.ghost_ball_pos:
            circles.append((
                traj.ghost_ball_pos.to_tuple(),
                self.ball_radius,
                '#00ffff',
                2
            ))

        # Target ball highlight - WHITE outline
        if traj.target_ball:
            circles.append((
                traj.target_ball.pos,
                self.ball_radius + 3,
                '#ffffff',
                2
            ))

        return circles

    def get_text_labels(self) -> List[Tuple[Tuple[float, float], str, str]]:
        """Get text labels for visualization."""
        if not self.current_trajectory or not self.current_trajectory.is_valid:
            return []

        labels = []
        traj = self.current_trajectory

        if traj.cue_ball_pos:
            # Cut angle label
            labels.append((
                (traj.cue_ball_pos.x, traj.cue_ball_pos.y - 20),
                f"Cut: {traj.cut_angle:.1f}°",
                "#ffffff"
            ))

            # Difficulty label
            colors = {
                'easy': '#00ff00',
                'medium': '#ffff00',
                'hard': '#ff8800',
                'impossible': '#ff0000'
            }
            labels.append((
                (traj.cue_ball_pos.x, traj.cue_ball_pos.y - 35),
                f"Difficulty: {traj.difficulty}",
                colors.get(traj.difficulty, '#ffffff')
            ))

        return labels


# ─── Utility Functions ─────────────────────────────────────────────────────

def point_to_line_distance(
    point: Tuple[float, float],
    line_start: Tuple[float, float],
    line_end: Tuple[float, float]
) -> float:
    """Calculate minimum distance from a point to a line segment."""
    px, py = point
    sx, sy = line_start
    ex, ey = line_end

    line_vec = (ex - sx, ey - sy)
    point_vec = (px - sx, py - sy)
    line_len_sq = line_vec[0] ** 2 + line_vec[1] ** 2

    if line_len_sq == 0:
        return math.sqrt(point_vec[0] ** 2 + point_vec[1] ** 2)

    t = max(0, min(1, (point_vec[0] * line_vec[0] + point_vec[1] * line_vec[1]) / line_len_sq))
    projection = (sx + t * line_vec[0], sy + t * line_vec[1])

    return math.sqrt((px - projection[0]) ** 2 + (py - projection[1]) ** 2)
