"""
Screen Capture Module for CrossPlatCoach.

Handles screen/window capture for both web and mobile (via scrcpy) versions.
"""

import time
import numpy as np
import mss
import mss.tools
import threading
from typing import Optional, Tuple


class ScreenCapture:
    """
    Handles fast screen/window capture.
    Works with both browser windows and scrcpy-mirrored mobile screens.
    """

    def __init__(self):
        self.game_region: Optional[Tuple[int, int, int, int]] = None  # (left, top, width, height)
        self._cached_image = None
        self._last_capture_time = 0

        # Window following support
        self._follow_window_title: Optional[str] = None
        self._follow_thread: Optional[threading.Thread] = None
        self._follow_stop = False
        self._follow_table_relative: Optional[Tuple[float, float, float, float]] = None

        # Thread-local storage for mss instances (thread-safe)
        self._thread_local = threading.local()

    def set_game_region(self, left: int, top: int, width: int, height: int):
        """Set the capture region manually."""
        self.game_region = (left, top, width, height)

    def set_game_region_from_window(self, window_rect: Tuple[int, int, int, int]):
        """Set capture region from window bounding box."""
        x, y, w, h = window_rect
        padding = 5
        self.game_region = (x - padding, y - padding, w + 2 * padding, h + 2 * padding)

    def _get_mss(self):
        """Get thread-local mss instance (thread-safe)."""
        if not hasattr(self._thread_local, 'sct'):
            self._thread_local.sct = mss.mss()
        return self._thread_local.sct

    def capture_full_screen(self) -> np.ndarray:
        """Capture the full primary monitor."""
        sct = self._get_mss()
        monitor = sct.monitors[1]  # Primary monitor
        screenshot = sct.grab(monitor)
        img = np.array(screenshot)
        return img[:, :, :3]  # BGRA → BGR

    def capture_game_region(self) -> Optional[np.ndarray]:
        """Capture only the game region."""
        if self.game_region is None:
            return self.capture_full_screen()

        sct = self._get_mss()
        left, top, width, height = self.game_region
        monitor = {"left": left, "top": top, "width": width, "height": height}

        try:
            screenshot = sct.grab(monitor)
            img = np.array(screenshot)
            return img[:, :, :3]
        except Exception as e:
            # Don't print every error, just return None
            return None

    def get_game_region_offset(self) -> Tuple[int, int]:
        """Get the offset of the game region from screen origin."""
        if self.game_region is None:
            return (0, 0)
        return (self.game_region[0], self.game_region[1])

    def follow_window(self, title_keyword: str, poll_interval: float = 0.5,
                      table_relative: Optional[Tuple[float, float, float, float]] = None):
        """Start following a window by title."""
        self._follow_window_title = title_keyword
        self._follow_table_relative = table_relative
        self._follow_stop = False

        if self._follow_thread and self._follow_thread.is_alive():
            return

        def _loop():
            while not self._follow_stop:
                try:
                    from platform_detector import PlatformDetector
                    detector = PlatformDetector()
                    wins = detector._find_all_game_windows()

                    if wins:
                        for t, rect in wins:
                            if title_keyword.lower() in t.lower():
                                if self._follow_table_relative:
                                    rel = self._follow_table_relative
                                    win_x, win_y, win_w, win_h = rect
                                    tx = int(round(win_x + rel[0] * win_w))
                                    ty = int(round(win_y + rel[1] * win_h))
                                    tw = int(round(rel[2] * win_w))
                                    th = int(round(rel[3] * win_h))
                                    self.set_game_region(tx, ty, tw, th)
                                else:
                                    self.set_game_region_from_window(rect)
                                break
                except Exception:
                    pass
                time.sleep(poll_interval)

        self._follow_thread = threading.Thread(target=_loop, daemon=True)
        self._follow_thread.start()

    def stop_follow(self):
        """Stop following window."""
        self._follow_stop = True
        if self._follow_thread:
            try:
                self._follow_thread.join(timeout=0.5)
            except Exception:
                pass
            self._follow_thread = None

    def close(self):
        """Release resources."""
        self.stop_follow()
        # Clean up thread-local mss instances
        if hasattr(self._thread_local, 'sct'):
            try:
                self._thread_local.sct.close()
            except Exception:
                pass
            delattr(self._thread_local, 'sct')
