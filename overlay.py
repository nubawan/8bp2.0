"""
Overlay Renderer for CrossPlatCoach.

Displays predictive trajectory lines and visual elements over the game.
Uses Tkinter for compatibility (PyGame optional).
"""

import tkinter as tk
import threading
import time
from typing import List, Tuple, Optional


class OverlayRenderer:
    """
    Transparent overlay window for drawing coaching visualizations.
    """

    def __init__(self, width: int = 1920, height: int = 1080):
        self.width = width
        self.height = height
        self.root = None
        self.canvas = None
        self.is_running = False
        self._thread: Optional[threading.Thread] = None

        # Visualization state
        self.trajectory_segments = []  # ((x1,y1), (x2,y2), color)
        self.circles = []  # ((x,y), radius, color, width)
        self.text_labels = []  # ((x,y), text, color)
        self.game_offset = (0, 0)
        self.game_window_rect = None  # (x, y, w, h) of game window

    def set_game_window(self, x: int, y: int, width: int, height: int):
        """Set the game window geometry for overlay positioning."""
        self.game_window_rect = (x, y, width, height)

    def start(self):
        """Start the overlay in a separate thread."""
        if self.is_running:
            return

        self._thread = threading.Thread(target=self._run_ui, daemon=True)
        self._thread.start()
        time.sleep(0.5)

    def _run_ui(self):
        """Main UI thread."""
        self.root = tk.Tk()
        self.root.title("Pool Coach Overlay")

        # Configure for transparency
        self.root.attributes('-topmost', True)
        self.root.attributes('-transparentcolor', 'black')
        self.root.attributes('-alpha', 1.0)  # Full opacity for debugging

        # Create canvas
        self.canvas = tk.Canvas(
            self.root,
            width=self.width,
            height=self.height,
            bg='black',
            highlightthickness=0
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # DISABLE click-through for debugging
        # self._set_click_through()

        # Size to game window if set, otherwise full screen
        if self.game_window_rect:
            x, y, w, h = self.game_window_rect
            self.width = w
            self.height = h
            self.root.geometry(f"{w}x{h}+{x}+{y}")
        else:
            screen_width = self.root.winfo_screenwidth()
            screen_height = self.root.winfo_screenheight()
            self.width = screen_width
            self.height = screen_height
            self.root.geometry(f"{screen_width}x{screen_height}+0+0")

        # Create canvas
        self.canvas = tk.Canvas(
            self.root,
            width=self.width,
            height=self.height,
            bg='black',
            highlightthickness=0
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # DISABLE click-through for debugging
        # self._set_click_through()

        self.is_running = True
        self._animate()
        self.root.mainloop()

    def _set_click_through(self):
        """Set window to be click-through (Windows only)."""
        try:
            import ctypes.wintypes
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x00080000
            WS_EX_TRANSPARENT = 0x00000020

            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            style |= WS_EX_LAYERED | WS_EX_TRANSPARENT
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        except Exception:
            pass

    def _animate(self):
        """Animation loop."""
        if not self.is_running:
            return

        self._render()
        self.root.after(30, self._animate)

    def _render(self):
        """Render all visual elements."""
        if not self.canvas:
            return

        self.canvas.delete("all")

        # Draw a test border to verify overlay is visible
        self.canvas.create_rectangle(
            2, 2, self.width - 2, self.height - 2,
            outline='red', width=3
        )

        ox, oy = self.game_offset

        # Draw trajectory lines
        for (x1, y1), (x2, y2), color in self.trajectory_segments:
            self.canvas.create_line(
                x1 + ox, y1 + oy,
                x2 + ox, y2 + oy,
                fill=color,
                width=2,
                capstyle=tk.ROUND
            )

        # Draw circles
        for (x, y), radius, color, width in self.circles:
            x1 = x + ox - radius
            y1 = y + oy - radius
            x2 = x + ox + radius
            y2 = y + oy + radius

            if width < 0:
                self.canvas.create_oval(x1, y1, x2, y2, fill=color, outline='')
            else:
                self.canvas.create_oval(x1, y1, x2, y2, outline=color, width=width)

        # Draw text
        for (x, y), text, color in self.text_labels:
            self.canvas.create_text(
                x + ox, y + oy,
                text=text,
                fill=color,
                font=('Arial', 12, 'bold'),
                anchor='sw'
            )

    # ─── Public Methods ─────────────────────────────────────────────────────

    def set_game_offset(self, x: int, y: int):
        """Set the game window offset."""
        self.game_offset = (x, y)

    def update(
        self,
        segments: List[Tuple[Tuple[float, float], Tuple[float, float], str]],
        circles: List[Tuple[Tuple[float, float], float, str, int]],
        labels: List[Tuple[Tuple[float, float], str, str]] = None
    ):
        """Update the visualization."""
        self.trajectory_segments = segments
        self.circles = circles
        self.text_labels = labels or []

    def clear(self):
        """Clear all visual elements."""
        self.trajectory_segments = []
        self.circles = []
        self.text_labels = []

    def stop(self):
        """Stop the overlay."""
        self.is_running = False
        if self.root:
            try:
                self.root.destroy()
            except Exception:
                pass
