"""
Platform Detection for CrossPlatCoach.

Detects whether the game is running on:
- Web version (Miniclip browser game)
- Mobile version (Android/iOS app mirrored via scrcpy)

Also handles window finding and platform-specific initialization.
"""

import sys
import subprocess
import time
from typing import Optional, Tuple, List
from dataclasses import dataclass


@dataclass
class PlatformInfo:
    """Information about the detected platform."""
    platform: str  # 'web', 'mobile', 'unknown'
    window_title: str
    window_rect: Tuple[int, int, int, int]  # (x, y, w, h)
    confidence: float  # 0.0 to 1.0


class PlatformDetector:
    """
    Detects the platform (web vs mobile) and locates the game window.
    """

    # Window title keywords for each platform
    WEB_KEYWORDS = [
        "8 Ball Pool",
        "8 ball pool",
        "miniclip",
        "8-ball",
        "pool miniclip"
    ]

    MOBILE_KEYWORDS = [
        "8 Ball Pool",  # scrcpy uses app name as window title
    ]

    # Keywords that indicate NON-game windows (to exclude)
    EXCLUDE_KEYWORDS = [
        "console", "terminal", "cmd", "powershell", "visual studio",
        "vscode", "code.exe", "bat", "script", "python"
    ]

    # Aspect ratio hints
    WEB_ASPECT_RATIO = (1.8, 2.2)  # Web game is roughly 2:1
    MOBILE_ASPECT_RATIO = (0.45, 0.65)  # Mobile is portrait (roughly 9:16)

    def __init__(self):
        self.last_detection: Optional[PlatformInfo] = None
        self.scrcpy_process = None

    def detect_platform(self, prefer_mobile: bool = False) -> Optional[PlatformInfo]:
        """
        Auto-detect the platform and find the game window.

        Args:
            prefer_mobile: If True, prioritize mobile detection (useful when scrcpy was just launched)

        Returns PlatformInfo if detected, None otherwise.
        """
        # If prefer_mobile is True, just find the first game window and classify as mobile
        if prefer_mobile:
            windows = self._find_all_game_windows()
            if windows:
                title, rect = windows[0]
                return PlatformInfo(
                    platform='mobile',
                    window_title=title,
                    window_rect=rect,
                    confidence=0.9
                )
            return None

        # Check if scrcpy is running - if so, prioritize mobile detection
        scrcpy_running = self._is_scrcpy_running()

        # First, try to find windows
        windows = self._find_all_game_windows()

        if not windows:
            return None

        # Analyze windows to determine platform
        best_match = None
        best_score = 0

        for title, rect in windows:
            score, platform = self._score_window(title, rect, scrcpy_running=scrcpy_running)
            if score > best_score:
                best_score = score
                best_match = PlatformInfo(
                    platform=platform,
                    window_title=title,
                    window_rect=rect,
                    confidence=score
                )

        self.last_detection = best_match
        return best_match

    def detect_web(self) -> Optional[PlatformInfo]:
        """Specifically detect web version."""
        windows = self._find_windows_by_keywords(self.WEB_KEYWORDS)
        if windows:
            title, rect = windows[0]
            return PlatformInfo(
                platform='web',
                window_title=title,
                window_rect=rect,
                confidence=0.9
            )
        return None

    def detect_mobile(self, scrcpy_running: bool = False) -> Optional[PlatformInfo]:
        """
        Detect mobile version (via scrcpy mirror).

        Args:
            scrcpy_running: If True, assumes scrcpy is already running.
                           If False, may try to launch scrcpy.
        """
        windows = self._find_windows_by_keywords(self.MOBILE_KEYWORDS)

        # Filter for likely scrcpy windows
        for title, rect in windows:
            # Check aspect ratio - mobile screens are portrait
            aspect = rect[2] / rect[3] if rect[3] > 0 else 0

            # scrcpy windows are typically portrait (aspect < 1)
            if aspect < 0.8 or 'scrcpy' in title.lower():
                return PlatformInfo(
                    platform='mobile',
                    window_title=title,
                    window_rect=rect,
                    confidence=0.85
                )

        # Try to launch scrcpy if not found
        if not scrcpy_running and self._can_launch_scrcpy():
            print("📱 Attempting to launch scrcpy...")
            if self._launch_scrcpy():
                time.sleep(3)  # Wait for scrcpy to start
                return self.detect_mobile(scrcpy_running=True)

        return None

    def _find_all_game_windows(self) -> List[Tuple[str, Tuple[int, int, int, int]]]:
        """Find all potential game windows."""
        windows = []

        # Try pygetwindow
        try:
            import pygetwindow as gw
            all_windows = gw.getAllWindows()

            for win in all_windows:
                title = (win.title or "").lower()
                # Exclude non-game windows
                if any(excl in title for excl in self.EXCLUDE_KEYWORDS):
                    continue
                # Check if any keyword matches
                if any(kw in title for kw in self.WEB_KEYWORDS + self.MOBILE_KEYWORDS):
                    if win.width > 100 and win.height > 100:
                        windows.append((win.title, (win.left, win.top, win.width, win.height)))
        except ImportError:
            pass
        except Exception:
            pass

        return windows

    def _find_windows_by_keywords(self, keywords: List[str]) -> List[Tuple[str, Tuple[int, int, int, int]]]:
        """Find windows matching specific keywords."""
        windows = []

        try:
            import pygetwindow as gw
            all_windows = gw.getAllWindows()

            for win in all_windows:
                title = (win.title or "").lower()
                if any(kw in title for kw in keywords):
                    if win.width > 100 and win.height > 100:
                        windows.append((win.title, (win.left, win.top, win.width, win.height)))
        except Exception:
            pass

        return windows

    def _score_window(self, title: str, rect: Tuple[int, int, int, int],
                      scrcpy_running: bool = False) -> Tuple[float, str]:
        """
        Score a window to determine its platform.

        Args:
            title: Window title
            rect: Window bounding box (x, y, w, h)
            scrcpy_running: Whether scrcpy process is detected running

        Returns (score, platform) where score is 0-1.
        Returns (0, 'unknown') if window doesn't match valid platform criteria.
        """
        title_lower = title.lower()
        score = 0.0
        platform = 'unknown'

        # Check aspect ratio
        aspect = rect[2] / rect[3] if rect[3] > 0 else 1.0

        # Check keywords
        web_matches = sum(1 for kw in self.WEB_KEYWORDS if kw in title_lower)
        mobile_matches = sum(1 for kw in self.MOBILE_KEYWORDS if kw in title_lower)

        # Web detection - requires landscape aspect ratio
        if web_matches > 0:
            web_score = 0.5 + (web_matches * 0.1)
            if self.WEB_ASPECT_RATIO[0] <= aspect <= self.WEB_ASPECT_RATIO[1]:
                web_score += 0.2

            # Reduce web score if scrcpy is running (likely a scrcpy window)
            if scrcpy_running:
                web_score -= 0.15

            if web_score > score:
                score = web_score
                platform = 'web'

        # Mobile detection
        # If scrcpy is running, be more permissive with aspect ratio
        # (scrcpy can mirror in both portrait and landscape)
        if mobile_matches > 0:
            if scrcpy_running:
                # When scrcpy is running, accept the window as mobile
                mobile_score = 0.7 + (mobile_matches * 0.1)
            elif aspect < 0.8:
                # Without scrcpy running, require portrait aspect ratio
                mobile_score = 0.5 + (mobile_matches * 0.15)
                # Higher score for correct portrait ratio
                if self.MOBILE_ASPECT_RATIO[0] <= aspect <= self.MOBILE_ASPECT_RATIO[1]:
                    mobile_score += 0.2
            else:
                # Has mobile keyword but wrong aspect ratio and no scrcpy
                if web_matches == 0:
                    return (0.0, 'unknown')
                mobile_score = 0.0

            if mobile_score > score:
                score = mobile_score
                platform = 'mobile'

        # Minimum score threshold for valid detection
        if score < 0.5:
            return (0.0, 'unknown')

        return (min(score, 1.0), platform)

    def _can_launch_scrcpy(self) -> bool:
        """Check if scrcpy is available."""
        try:
            result = subprocess.run(['scrcpy', '--version'],
                                   capture_output=True,
                                   timeout=2)
            return result.returncode == 0
        except Exception:
            return False

    def _is_scrcpy_running(self) -> bool:
        """Check if scrcpy process is currently running."""
        try:
            # Check for scrcpy.exe process
            result = subprocess.run(
                ['tasklist', '/FI', 'IMAGENAME eq scrcpy.exe'],
                capture_output=True,
                text=True,
                timeout=2
            )
            return 'scrcpy.exe' in result.stdout
        except Exception:
            # Fallback: try ps on Windows/Cygwin/Git Bash
            try:
                result = subprocess.run(
                    ['ps', '-A'],
                    capture_output=True,
                    text=True,
                    timeout=2
                )
                return 'scrcpy' in result.stdout.lower()
            except Exception:
                return False

    def _launch_scrcpy(self) -> bool:
        """Launch scrcpy with appropriate settings."""
        try:
            cmd = [
                'scrcpy',
                '--window-title', '8 Ball Pool',
                '--always-on-top',
                '--max-size', '1024'
            ]
            self.scrcpy_process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            return True
        except Exception:
            return False

    def cleanup(self):
        """Clean up resources (close scrcpy if we launched it)."""
        if self.scrcpy_process:
            try:
                self.scrcpy_process.terminate()
            except Exception:
                pass
            self.scrcpy_process = None


# Convenience functions

def detect_game() -> Optional[PlatformInfo]:
    """Quick detection - returns platform info or None."""
    detector = PlatformDetector()
    info = detector.detect_platform()
    detector.cleanup()
    return info


def is_web_available() -> bool:
    """Check if web version window is available."""
    detector = PlatformDetector()
    result = detector.detect_web() is not None
    detector.cleanup()
    return result


def is_mobile_available() -> bool:
    """Check if mobile/scrcpy version is available."""
    detector = PlatformDetector()
    result = detector.detect_mobile() is not None
    detector.cleanup()
    return result
