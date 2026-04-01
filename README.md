# CrossPlatCoach - Cross-Platform Pool Coach

A visual coaching overlay for 8 Ball Pool that works on both web and mobile versions.

## Features

- **Auto-detects platform**: Web (Miniclip browser) or Mobile (scrcpy mirror)
- **Visual trajectory prediction**: Shows ghost ball, cut angle, deflection path
- **Real-time overlay**: Transparent overlay with predictive lines
- **No automation**: Coaching tool only - player still aims and shoots

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# For mobile: Install scrcpy (https://github.com/Genymobile/scrcpy)

# Run (auto-detects platform)
python main.py
```

## Platform Setup

### Web Version
1. Open 8 Ball Pool in your browser
2. Make sure the table is fully visible
3. Run `python main.py`

### Mobile Version (scrcpy)
1. **Download scrcpy** from https://github.com/Genymobile/scrcpy/releases
2. Extract and place `scrcpy.exe` in `CrossPlatCoach/scrcpy/` folder
3. Connect your Android device via USB (enable USB debugging)
4. Run `python main.py`
5. When prompted, press `Y` to launch scrcpy automatically
6. Open 8 Ball Pool on your device

**Note:** The coach will auto-launch scrcpy if placed in the correct folder!

## Files

| File | Purpose |
|------|---------|
| `main.py` | Main entry point with auto-detection |
| `coach.py` | Trajectory prediction (ghost ball method) |
| `detector.py` | Ball/table/pocket detection (OpenCV) |
| `capture.py` | Screen capture (mss) |
| `overlay.py` | Transparent overlay renderer (Tkinter) |
| `platform_detector.py` | Auto-detects web vs mobile |
| `config.py` | Platform-specific settings |

## Visualization

```
RED LINE:    Cue ball → Ghost ball (your aim)
YELLOW LINE:  Ghost ball → Target ball (contact)
GREEN LINE:   Target ball → Pocket (predicted path)
CYAN CIRCLE:  Ghost ball position (where to aim)
WHITE CIRCLE: Target ball highlight
TEXT:         Cut angle, difficulty rating
```

## Safety Notes

- This is a **visual coaching tool** - it does NOT send any inputs
- The player still aims and shoots manually
- Much safer to use than full autoplay bots
- Works for practice and learning
"# 8bp2.0" 
