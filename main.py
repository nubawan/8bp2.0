"""
CrossPlatCoach - Main Entry Point

A visual coaching overlay for 8 Ball Pool that works on:
- Web version (Miniclip browser game)
- Mobile version (Android app mirrored via scrcpy)

This is a COACHING TOOL - visual guidance only, no automation.
"""

import sys
import os
import time
import subprocess
import threading
import cv2
import numpy as np
from typing import Optional

# Add local scrcpy to path for imports if needed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from platform_detector import PlatformDetector, PlatformInfo
from capture import ScreenCapture
from detector import PoolDetector, SimpleBall, SimplePocket
from coach import PoolCoach, Vector2
from overlay import OverlayRenderer
from config import get_config

# Global for manual calibration
manual_calibration_points = []


class CrossPlatCoachSystem:
    """
    Main coach system that auto-detects platform and runs appropriate coach.
    """

    def __init__(self):
        self.platform_info: Optional[PlatformInfo] = None
        self.capture = ScreenCapture()
        self.detector = None
        self.coach = None
        self.overlay = OverlayRenderer()

        self.is_running = False
        self._coach_thread = None
        self.scrcpy_process = None

    def _get_scrcpy_path(self) -> str:
        """Get the path to local scrcpy executable."""
        script_dir = os.path.dirname(os.path.abspath(__file__))
        scrcpy_path = os.path.join(script_dir, "scrcpy", "scrcpy.exe")
        if os.path.exists(scrcpy_path):
            return scrcpy_path
        return "scrcpy"  # Fall back to PATH

    def _launch_scrcpy(self) -> bool:
        """Launch scrcpy from the local folder."""
        scrcpy_exe = self._get_scrcpy_path()

        print(f"📱 Launching scrcpy from: {scrcpy_exe}")

        cmd = [
            scrcpy_exe,
            "--window-title", "8 Ball Pool",
            "--always-on-top",
            "--max-size", "1024",
            "--no-display",  # Don't scrcpy display (we capture the window)
        ]

        # Remove --no-display if it causes issues (some versions don't support it)
        cmd = [scrcpy_exe, "--window-title", "8 Ball Pool", "--always-on-top", "--max-size", "1024"]

        try:
            self.scrcpy_process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            print("✅ scrcpy launched!")
            print("   ⏳ Waiting for scrcpy window to open... (3 seconds)")
            time.sleep(3)  # Give scrcpy time to open
            print("   Open 8 Ball Pool on your device now if not already open...")
            return True
        except FileNotFoundError:
            print(f"❌ scrcpy not found at: {scrcpy_exe}")
            print("   Make sure scrcpy.exe is in the CrossPlatCoach/scrcpy/ folder")
            return False
        except Exception as e:
            print(f"❌ Failed to launch scrcpy: {e}")
            return False

    def _manual_calibrate_table(self, capture: ScreenCapture) -> Optional[object]:
        """Manual table calibration by clicking 4 corners."""
        global manual_calibration_points
        manual_calibration_points = []

        # Get a frame
        img = capture.capture_game_region()
        if img is None:
            return None

        display_img = img.copy()
        window_name = "Manual Calibration - Click 4 corners (Top-left, Top-right, Bottom-right, Bottom-left)"
        cv2.namedWindow(window_name)

        def mouse_callback(event, x, y, flags, param):
            global manual_calibration_points
            if event == cv2.EVENT_LBUTTONDOWN:
                manual_calibration_points.append((x, y))
                cv2.circle(display_img, (x, y), 5, (0, 255, 0), -1)
                cv2.putText(display_img, str(len(manual_calibration_points)), (x + 10, y),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                cv2.imshow(window_name, display_img)

                if len(manual_calibration_points) == 4:
                    cv2.destroyAllWindows()

        cv2.setMouseCallback(window_name, mouse_callback)
        cv2.imshow(window_name, display_img)
        print("📍 Click 4 corners of the table in order:")
        print("   1. Top-left corner")
        print("   2. Top-right corner")
        print("   3. Bottom-right corner")
        print("   4. Bottom-left corner")
        cv2.waitKey(0)
        cv2.destroyAllWindows()

        if len(manual_calibration_points) != 4:
            return None

        # Create a simple table object from the points
        from detector import SimpleTable, SimplePocket
        p1, p2, p3, p4 = manual_calibration_points
        x = min(p1[0], p4[0])
        y = min(p1[1], p2[1])
        w = max(p2[0], p3[0]) - x
        h = max(p3[1], p4[1]) - y

        table = SimpleTable(x, y, w, h)

        # Add pockets at corners for manual calibration
        pocket_radius = 15
        table.pockets = [
            SimplePocket(x + 10, y + 10, "corner", pocket_radius),              # Top-left
            SimplePocket(x + w - 10, y + 10, "corner", pocket_radius),         # Top-right
            SimplePocket(x + 10, y + h - 10, "corner", pocket_radius),         # Bottom-left
            SimplePocket(x + w - 10, y + h - 10, "corner", pocket_radius),    # Bottom-right
        ]

        return table

    def detect_and_initialize(self) -> bool:
        """Auto-detect platform and initialize."""
        print("=" * 60)
        print("🎱 CROSS-PLATFORM POOL COACH")
        print("=" * 60)
        print()

        # First, try to detect existing windows
        print("🔍 Looking for game window...")
        detector = PlatformDetector()
        self.platform_info = detector.detect_platform()

        # If no window found, offer to launch scrcpy
        if not self.platform_info:
            print("⚠️  No game window detected.")
            print()

            # Check if we have local scrcpy
            scrcpy_path = self._get_scrcpy_path()
            has_scrcpy = os.path.exists(scrcpy_path) or scrcpy_path != "scrcpy"

            if has_scrcpy:
                print(f"📱 Found scrcpy at: {scrcpy_path}")
                choice = input("Launch scrcpy for mobile version? (Y/n): ").lower()
                if choice != 'n':
                    if not self._launch_scrcpy():
                        return False

                    # Wait for scrcpy window to appear
                    print("⏳ Waiting for scrcpy window...")
                    for i in range(20):  # Wait up to 10 seconds
                        time.sleep(0.5)
                        # Pass prefer_mobile=True since we just launched scrcpy
                        self.platform_info = detector.detect_platform(prefer_mobile=True)
                        if self.platform_info:
                            break
                        if i % 4 == 0:
                            print(f"   Still waiting... ({i//2 + 1}s)")

                    if not self.platform_info:
                        print("❌ scrcpy window not detected!")
                        return False
            else:
                print("Please either:")
                print("  1. Open 8 Ball Pool in your browser (web version)")
                print("  2. Place scrcpy.exe in CrossPlatCoach/scrcpy/ folder (mobile)")
                return False

        platform = self.platform_info.platform
        print(f"✅ Detected: {platform.upper()} version")
        print(f"   Window: {self.platform_info.window_title}")
        print(f"   Rect: {self.platform_info.window_rect}")
        print()

        # Ask for calibration mode
        print("Calibration mode:")
        print("  1. Auto (detect table automatically)")
        print("  2. Manual (click 4 corners of table)")
        calib_choice = input("Choose calibration mode [1/2]: ").lower()
        use_manual = calib_choice == '2' or calib_choice == 'm' or calib_choice == 'manual'

        # Initialize platform-specific components
        self.detector = PoolDetector(platform)
        self.coach = PoolCoach(platform)

        # Debug window flag
        self.show_debug = True  # Set to False to disable debug window
        if self.show_debug:
            cv2.namedWindow("Debug Detection", cv2.WINDOW_NORMAL)
            cv2.resizeWindow("Debug Detection", 640, 480)

        # Set up capture region
        title, rect = self.platform_info.window_title, self.platform_info.window_rect
        win_x, win_y, win_w, win_h = rect
        self.capture.set_game_region_from_window(rect)

        # Try to detect table to refine region
        print("🎯 Detecting table...")
        img = self.capture.capture_game_region()
        if img is not None and img.size > 0:
            print(f"   Captured image: {img.shape[1]}x{img.shape[0]}")

            if use_manual:
                table = self._manual_calibrate_table(self.capture)
            else:
                table = self.detector.detect_table(img)

            if table:
                print(f"✅ Table detected: {table.width}x{table.height}")

                # Set detector table
                self.detector.table = table
                self.detector.is_calibrated = True

                # Refine to table region
                abs_x = self.capture.game_region[0] + table.x
                abs_y = self.capture.game_region[1] + table.y

                # IMPORTANT: After refining capture to table, reset table coordinates to (0, 0)
                # because the captured image will now be exactly the table
                self.capture.set_game_region(abs_x, abs_y, table.width, table.height)

                # Reset table coordinates to (0, 0) since capture region is now exactly the table
                table.x = 0
                table.y = 0

                # Compute relative for window following
                rel_x = (abs_x - win_x) / win_w
                rel_y = (abs_y - win_y) / win_h
                rel_w = table.width / win_w
                rel_h = table.height / win_h

                # Follow window
                self.capture.follow_window(title, table_relative=(rel_x, rel_y, rel_w, rel_h))

                # Update overlay to table region
                self.overlay.set_game_window(abs_x, abs_y, table.width, table.height)
                # Reset offset since overlay is now at table position
                self.overlay.set_game_offset(0, 0)
            else:
                print("⚠️  Table detection failed, using full window")
                # Save debug image
                try:
                    debug_path = os.path.join(os.path.dirname(__file__), "debug_capture.png")
                    cv2.imwrite(debug_path, img)
                    print(f"   Debug image saved to: {debug_path}")
                except Exception as e:
                    print(f"   Could not save debug image: {e}")
                self.capture.follow_window(title)

                # Set overlay window geometry to match full game window
                self.overlay.set_game_window(win_x, win_y, win_w, win_h)
                # Set overlay offset relative to game window
                offset = self.capture.get_game_region_offset()
                relative_offset = (offset[0] - win_x, offset[1] - win_y)
                self.overlay.set_game_offset(*relative_offset)

        print("✅ Initialization complete!")
        print()
        return True

    def start(self) -> bool:
        """Start the coach system."""
        if not self.platform_info:
            print("❌ Not initialized!")
            return False

        if self.is_running:
            print("Already running!")
            return False

        self.is_running = True

        # Start overlay
        print("▶️  Starting overlay...")
        self.overlay.start()

        # Start coach loop
        self._coach_thread = threading.Thread(target=self._coach_loop, daemon=True)
        self._coach_thread.start()

        print("✅ Coach started!")
        print()
        print("INSTRUCTIONS:")
        print("  - Move your mouse over the game to see trajectories")
        print("  - Press Ctrl+C in this terminal to stop")
        print()

        return True

    def _coach_loop(self):
        """Main coach loop."""
        last_capture = 0
        debug_counter = 0

        while self.is_running:
            try:
                # Capture
                img = self.capture.capture_game_region()
                if img is None:
                    time.sleep(0.1)
                    continue

                # Validate image is not empty
                if img.size == 0 or img.shape[0] == 0 or img.shape[1] == 0:
                    self.overlay.clear()
                    time.sleep(0.1)
                    continue

                # Detect balls
                balls = self.detector.detect_balls(img)

                # Debug: show table region info
                if debug_counter % 40 == 0 and self.detector.table:
                    t = self.detector.table
                    print(f"   Table region: x={t.x}, y={t.y}, w={t.width}, h={t.height}")
                    print(f"   Image shape: {img.shape}")
                    if t.y + t.height <= img.shape[0] and t.x + t.width <= img.shape[1]:
                        print(f"   Table region valid ✓")
                    else:
                        print(f"   Table region INVALID - extends beyond image")

                # Show debug visualization
                if self.show_debug and img is not None:
                    debug_img = img.copy()

                    # Draw table border
                    if self.detector.table:
                        t = self.detector.table
                        # Clamp table rectangle to image bounds
                        y1 = max(0, min(t.y, img.shape[0] - 1))
                        y2 = max(0, min(t.y + t.height, img.shape[0]))
                        x1 = max(0, min(t.x, img.shape[1] - 1))
                        x2 = max(0, min(t.x + t.width, img.shape[1]))
                        cv2.rectangle(debug_img, (x1, y1), (x2, y2), (0, 255, 0), 2)

                        # Show extracted table region in a separate window
                        if y2 > y1 and x2 > x1:
                            table_extract = img[y1:y2, x1:x2]
                            if table_extract.size > 0:
                                # Resize for visibility if too small
                                if table_extract.shape[0] < 100 or table_extract.shape[1] < 100:
                                    scale = max(1, 200 // min(table_extract.shape[:2]))
                                    table_extract = cv2.resize(table_extract, None,
                                                                 fx=scale, fy=scale,
                                                                 interpolation=cv2.INTER_NEAREST)
                                cv2.imshow("Table Extract (for ball detection)", table_extract)

                    # Draw detected balls
                    for b in balls:
                        bx, by = int(b.pos[0]), int(b.pos[1])
                        br = int(b.radius)
                        # Color mapping
                        color_map = {
                            0: (255, 255, 255),  # Cue - white
                            1: (0, 255, 255),    # Yellow
                            2: (255, 0, 0),      # Blue
                            3: (0, 0, 255),      # Red
                            8: (0, 0, 0),        # Black
                        }
                        color = color_map.get(b.number, (128, 128, 128))
                        cv2.circle(debug_img, (bx, by), br, color, -1)
                        cv2.circle(debug_img, (bx, by), br + 2, (0, 255, 0), 2)
                        cv2.putText(debug_img, str(b.number), (bx - 5, by - br - 5),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

                    cv2.imshow("Debug Detection", debug_img)
                    cv2.waitKey(1)

                # Debug output every 2 seconds
                debug_counter += 1
                if debug_counter % 40 == 0:
                    print(f"🔍 Debug: {len(balls)} balls detected")
                    if balls:
                        for b in balls[:5]:  # Show first 5
                            print(f"   Ball {b.number}: {b.pos}")

                if not balls:
                    self.overlay.clear()
                    time.sleep(0.1)
                    continue

                # Find cue ball
                cue_ball = next((b for b in balls if b.number == 0), None)
                if not cue_ball:
                    if debug_counter % 40 == 0:
                        print("⚠️  No cue ball detected")
                    self.overlay.clear()
                    time.sleep(0.1)
                    continue

                # Get pockets
                pockets = self.detector.table.pockets if self.detector.table else []

                # Calculate prediction
                # For demo, aim at table center (in production, track actual mouse)
                if self.detector.table:
                    aim_pos = self.detector.table.center
                else:
                    aim_pos = (400, 300)

                trajectory = self.coach.calculate_shot_prediction(
                    cue_ball, balls, pockets, aim_pos=aim_pos
                )

                # Update overlay
                if trajectory and trajectory.is_valid:
                    segments = self.coach.get_trajectory_segments()
                    circles = self.coach.get_circles()
                    labels = self.coach.get_text_labels()

                    self.overlay.update(segments, circles, labels)
                    if debug_counter % 40 == 0:
                        print("✅ Trajectory updated")
                else:
                    self.overlay.clear()
                    if debug_counter % 40 == 0:
                        print("⚠️  Trajectory invalid")

                time.sleep(0.05)  # ~20 FPS

            except cv2.error as e:
                # OpenCV errors (usually empty image)
                self.overlay.clear()
                time.sleep(0.1)
            except Exception as e:
                print(f"Error in coach loop: {e}")
                time.sleep(0.5)

    def stop(self):
        """Stop the coach."""
        self.is_running = False
        self.overlay.stop()
        self.capture.stop_follow()
        self.capture.close()

        # Close debug windows
        if self.show_debug:
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass

        # Close scrcpy if we launched it
        if self.scrcpy_process:
            try:
                print("📱 Closing scrcpy...")
                self.scrcpy_process.terminate()
                self.scrcpy_process.wait(timeout=3)
            except Exception:
                try:
                    self.scrcpy_process.kill()
                except Exception:
                    pass
            self.scrcpy_process = None

        print("⏹ Coach stopped")

    def run(self):
        """Run interactively."""
        try:
            while self.is_running:
                time.sleep(0.5)
        except KeyboardInterrupt:
            print("\n👋 Interrupted")
            self.stop()


def main():
    """Main entry point."""
    system = CrossPlatCoachSystem()

    if not system.detect_and_initialize():
        print("❌ Failed to initialize")
        return 1

    if not system.start():
        print("❌ Failed to start")
        return 1

    system.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
