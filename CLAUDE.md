# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

CrossPlatCoach is a **visual coaching overlay** for 8 Ball Pool that works on both web and mobile platforms. It does **NOT automate gameplay** - it only provides predictive trajectory visualization to help players learn.

**Core Pipeline**: Screen Capture → Ball/Table Detection → Trajectory Prediction → Overlay Visualization

## Running the System

```bash
# Install dependencies
pip install -r requirements.txt

# Run (auto-detects web vs mobile)
python main.py
```

### Web Version Setup
1. Open 8 Ball Pool in browser
2. Make sure table is fully visible
3. Run `python main.py`

### Mobile Version Setup
1. Download scrcpy from https://github.com/Genymobile/scrcpy/releases
2. Place `scrcpy.exe` in `CrossPlatCoach/scrcpy/` folder
3. Connect Android device via USB (enable USB debugging)
4. Run `python main.py` - it will auto-launch scrcpy if detected
5. Open 8 Ball Pool on device

**The coach will auto-launch scrcpy** if the executable is in the scrcpy/ folder.

## Architecture

### Module Dependencies

```
main.py (orchestrator)
  ├── platform_detector.py (PlatformDetector) — Auto-detects web vs mobile
  ├── capture.py (ScreenCapture) — mss-based screen/window capture
  ├── detector.py (PoolDetector) — OpenCV ball/table/pocket detection
  ├── coach.py (PoolCoach) — Trajectory prediction (ghost ball method)
  ├── overlay.py (OverlayRenderer) — Tkinter transparent overlay
  └── config.py — Ball colors, HSV ranges, platform-specific configs
```

### Key Components

**platform_detector.py** — `PlatformDetector` class:
- Auto-detects platform by window title keywords and aspect ratio
- Web: looks for "8 Ball Pool", "miniclip" keywords, ~2:1 aspect ratio
- Mobile: looks for "scrcpy", portrait aspect ratio
- Returns `PlatformInfo` with platform, window title, and rect

**config.py** — Platform-specific configurations:
- `BALL_COLORS`: RGB display colors and HSV detection ranges for all 16 balls
- `DetectionConfig` dataclass: ball radii, table HSV, pocket offsets, detection scale
- `WEB_CONFIG`: tuned for Miniclip browser rendering
- `MOBILE_CONFIG`: adjusted for mobile app rendering via scrcpy
- `get_config(platform)`: returns appropriate config

**capture.py** — `ScreenCapture` class:
- Uses `mss` for fast screen capture
- **Thread-safe**: uses thread-local mss instances (`self._thread_local`)
- `follow_window(title, table_relative)`: tracks window movement with optional relative table position
- `set_game_region()`: sets capture rect manually
- `capture_game_region()`: returns BGR numpy array

**detector.py** — `PoolDetector` class:
- `detect_table()`: HSV green-felt masking, finds largest contour, validates aspect ratio
- `detect_balls()`: iterates through BALL_COLORS HSV ranges, uses contour circularity + HoughCircles fallback
- `_check_if_stripe()`: white-band ratio analysis for stripe/solid classification
- `_detect_pockets()`: geometric pocket placement based on table dimensions
- Simple dataclasses: `SimpleBall`, `SimplePocket`, `SimpleTable`

**coach.py** — `PoolCoach` class:
- `Vector2` class for geometric calculations
- `calculate_shot_prediction()`: Finds first collision, ghost ball position, cut angle
- Ghost Ball Method: `ghost_pos = target_pos - normalize(cue_pos - target_pos) * 2 * radius`
- `_find_best_pocket()`: Scores pockets by deflection alignment and distance
- `_assess_difficulty()`: easy/medium/hard/impossible based on cut angle and distance
- Output methods: `get_trajectory_segments()`, `get_circles()`, `get_text_labels()`

**overlay.py** — `OverlayRenderer` class:
- Tkinter-based transparent overlay window
- Runs in separate daemon thread
- Windows click-through support via ctypes (WS_EX_TRANSPARENT)
- Visual elements: trajectory lines (colors), circles (ghost ball, highlights), text labels

**main.py** — `CrossPlatCoachSystem` class:
1. `detect_and_initialize()`: Auto-detect platform, launch scrcpy if needed, detect table
2. `start()`: Start overlay and coach loop thread
3. `_coach_loop()`: Continuous capture → detect → predict → visualize cycle

### Data Flow

```
PlatformDetector.detect_platform() → PlatformInfo
    ↓
ScreenCapture.set_game_region_from_window(rect)
    ↓
PoolDetector.detect_table(image) → SimpleTable (sets is_calibrated=True)
    ├── Auto-detect pockets at geometric corners
    └── Sets capture to table region via relative coords
    ↓
[Coach Loop - continuous]
ScreenCapture.capture_game_region() → np.ndarray (BGR)
    ↓
PoolDetector.detect_balls(image) → List[SimpleBall]
    ├── Detects cue ball (white)
    ├── Detects colored balls via HSV ranges
    └── Deduplicates nearby detections
    ↓
PoolCoach.calculate_shot_prediction(cue_ball, balls, pockets, aim_pos) → ShotTrajectory
    ├── _find_first_collision() → which ball will be hit
    ├── Calculate ghost ball position (2× radius from target)
    ├── Calculate cut angle (cue→target vs cue→ghost)
    ├── _find_best_pocket() for deflection direction
    └── _assess_difficulty()
    ↓
OverlayRenderer.update(segments, circles, labels) → Visual overlay
    ├── RED line: Cue → Ghost (aim)
    ├── YELLOW line: Ghost → Target (contact)
    ├── GREEN line: Target → Pocket (deflection)
    └── CYAN circle: Ghost ball position
```

## Platform Differences

| Setting | Web | Mobile |
|---------|-----|--------|
| Ball radius | ~13px | ~15px |
| Table padding | 4% | 3% |
| Pocket offset | 2% | 1.5% |
| Detection scale | 0.5 | 0.6 |
| Capture interval | 100ms | 150ms |

## Visualization Guide

```
RED LINE:     Cue ball → Ghost ball (your aim direction)
YELLOW LINE:  Ghost ball → Target ball (contact point)
GREEN LINE:   Target ball → Pocket (predicted deflection)
CYAN CIRCLE:  Ghost ball position (where to aim)
WHITE CIRCLE: Target ball highlight
TEXT:         Cut angle, difficulty rating
```

## Important Notes

- **Detector must be calibrated** (`is_calibrated=True`) before ball detection works
- **Thread-safe capture**: Each thread gets its own mss instance via thread-local storage
- **Window following**: Uses relative table coordinates to track window movement
- **Click-through overlay**: Windows only, uses ctypes to set WS_EX_TRANSPARENT
- **No automation**: This is a visual coaching tool only - player still aims and shoots
- HSV ranges are tuned for 8 Ball Pool rendering on both platforms

## Development Tips

- **Adjust HSV ranges** in `config.py` if ball classification fails
- **BALL_COLORS** contains both RGB (display) and HSV (detection) for all 16 balls
- `BALL_MIN_RADIUS`/`BALL_MAX_RADIUS` control detection sensitivity per platform
- Window following with `table_relative` keeps capture region stable when window moves
- Debug visualization: `draw_detections(image, table, balls)` returns annotated image
