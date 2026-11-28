"""Static configuration for the Tetris game.

This module deliberately contains **only** plain constants and pure helper
functions.  Every other module (``board``, ``ui``, ``main``, ...) may import
from here without any risk of a circular import; nothing in this file imports
game code, only the ``pygame`` key constants that are used as bindings.

All geometry values are expressed in cells and derive the pixel sizes further
down, so changing ``CELL_SIZE`` or ``GRID_COLS`` resizes the whole window.
"""

from __future__ import annotations

from typing import Dict, Tuple, Union

import pygame

# ---------------------------------------------------------------------------
# Type aliases
# ---------------------------------------------------------------------------
RGB = Tuple[int, int, int]
RGBA = Tuple[int, int, int, int]
ColorLike = Union[RGB, RGBA]

# ---------------------------------------------------------------------------
# Board geometry
# ---------------------------------------------------------------------------
GRID_COLS: int = 10
"""Number of columns of the playfield."""

GRID_ROWS: int = 20
"""Number of *visible* rows of the playfield."""

HIDDEN_ROWS: int = 2
"""Spawn buffer above the visible playfield (never drawn)."""

CELL_SIZE: int = 32
"""Side length in pixels of a single cell."""

TOTAL_ROWS: int = GRID_ROWS + HIDDEN_ROWS
"""Total number of grid rows including the hidden spawn buffer."""

PLAYFIELD_WIDTH: int = GRID_COLS * CELL_SIZE
"""Width in pixels of the visible playfield."""

PLAYFIELD_HEIGHT: int = GRID_ROWS * CELL_SIZE
"""Height in pixels of the visible playfield."""

# ---------------------------------------------------------------------------
# Window layout
# ---------------------------------------------------------------------------
MARGIN: int = 20
"""Uniform padding around the playfield and the sidebar."""

SIDEBAR_WIDTH: int = 220
"""Width in pixels of the HUD / next-piece sidebar."""

WINDOW_WIDTH: int = MARGIN * 3 + PLAYFIELD_WIDTH + SIDEBAR_WIDTH
"""Total window width: margin | playfield | margin | sidebar | margin."""

WINDOW_HEIGHT: int = MARGIN * 2 + PLAYFIELD_HEIGHT
"""Total window height: margin | playfield | margin."""

PLAYFIELD_X: int = MARGIN
"""Left pixel coordinate of the playfield."""

PLAYFIELD_Y: int = MARGIN
"""Top pixel coordinate of the playfield."""

SIDEBAR_X: int = MARGIN * 2 + PLAYFIELD_WIDTH
"""Left pixel coordinate of the sidebar."""

FPS: int = 60
"""Target frames per second of the main loop."""

TITLE: str = "Tetris"
"""Caption of the game window."""

# ---------------------------------------------------------------------------
# Gravity / timing
# ---------------------------------------------------------------------------
GRAVITY_BASE: float = 0.8
"""Seconds per cell at level 1."""

GRAVITY_FACTOR: float = 0.8
"""Multiplicative speed-up applied for every level gained."""

GRAVITY_MIN: float = 0.05
"""Hard cap (in seconds per cell) so gravity never becomes absurd."""

SOFT_DROP_FACTOR: int = 20
"""Soft drop moves this many times faster than normal gravity."""


def get_gravity_interval(level: int) -> float:
    """Return the gravity interval (seconds per cell) for ``level``.

    A classic style curve::

        interval = GRAVITY_BASE * GRAVITY_FACTOR ** (level - 1)

    clamped to ``GRAVITY_MIN``.  The function is pure: the same ``level``
    always yields the same value and no global state is touched.

    Args:
        level: Current level, 1-based.  Values below 1 are treated as 1.

    Returns:
        Seconds that must elapse before the active piece falls one cell.
    """
    level = max(1, int(level))
    interval = GRAVITY_BASE * (GRAVITY_FACTOR ** (level - 1))
    return max(GRAVITY_MIN, interval)


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
SCORE_SINGLE: int = 100
SCORE_DOUBLE: int = 300
SCORE_TRIPLE: int = 500
SCORE_TETRIS: int = 800

SOFT_DROP_POINTS: int = 1
"""Points awarded per cell dropped while holding the soft-drop key."""

HARD_DROP_POINTS: int = 2
"""Points awarded per cell dropped by a hard drop."""

LINES_PER_LEVEL: int = 10
"""Number of cleared lines needed to advance one level."""

LINE_SCORES: Dict[int, int] = {
    1: SCORE_SINGLE,
    2: SCORE_DOUBLE,
    3: SCORE_TRIPLE,
    4: SCORE_TETRIS,
}
"""Base score for clearing 1..4 lines at the same time."""


def score_for_lines(num_lines: int, level: int = 1) -> int:
    """Return the score awarded for clearing ``num_lines`` at ``level``.

    Args:
        num_lines: Number of lines cleared at once (1..4).
        level: Current level, used as a multiplier (clamped to >= 1).

    Returns:
        ``LINE_SCORES[num_lines] * level``, or ``0`` when ``num_lines`` is
        0 or not a valid simultaneous clear (e.g. negative or > 4).
    """
    value = LINE_SCORES.get(num_lines, 0)
    if value == 0:
        return 0
    return value * max(1, int(level))


# ---------------------------------------------------------------------------
# Colours (RGB / RGBA tuples)
# ---------------------------------------------------------------------------
BACKGROUND: RGB = (18, 18, 24)
PLAYFIELD_BG: RGB = (26, 26, 34)
GRID_LINE: RGB = (42, 42, 54)
BORDER: RGB = (72, 72, 94)
TEXT_PRIMARY: RGB = (236, 238, 245)
TEXT_SECONDARY: RGB = (140, 146, 166)
ACCENT: RGB = (0, 200, 255)
GHOST: RGB = (150, 156, 176)
PAUSE_OVERLAY: RGBA = (10, 10, 14, 190)
GAMEOVER_OVERLAY: RGBA = (10, 10, 14, 215)

COLOR: Dict[str, RGB] = {
    "I": (34, 211, 238),   # cyan
    "O": (250, 204, 21),   # yellow
    "T": (167, 108, 255),  # purple
    "S": (74, 222, 128),   # green
    "Z": (248, 89, 89),    # red
    "J": (77, 133, 255),   # blue
    "L": (255, 159, 67),   # orange
}
"""Fill colour of each of the seven tetrominoes, keyed by letter."""

FALLBACK_COLOR: RGB = (160, 160, 176)
"""Colour used when an unknown piece letter is requested."""

# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------
FONT_HUD_LABEL: int = 18
FONT_HUD_VALUE: int = 26
FONT_TITLE: int = 56
FONT_OVERLAY: int = 40
FONT_SMALL: int = 14

# ---------------------------------------------------------------------------
# Key bindings (documented here so every module agrees on the controls)
# ---------------------------------------------------------------------------
KEY_LEFT: int = pygame.K_LEFT
"""Move the active piece one column to the left."""

KEY_RIGHT: int = pygame.K_RIGHT
"""Move the active piece one column to the right."""

KEY_DOWN: int = pygame.K_DOWN
"""Soft drop (accelerated fall while held)."""

KEY_UP: int = pygame.K_UP
"""Rotate the active piece clockwise."""

KEY_ROTATE_CCW: int = pygame.K_z
"""Rotate the active piece counter-clockwise."""

KEY_ROTATE_CW: int = pygame.K_x
"""Explicit clockwise rotation key (``KEY_UP`` does the same)."""

KEY_HARD_DROP: int = pygame.K_SPACE
"""Drop the active piece to the lowest legal position and lock it."""

KEY_PAUSE: int = pygame.K_p
"""Toggle the pause state."""

KEY_RESTART: int = pygame.K_r
"""Restart the game after a game over."""

KEY_QUIT: Tuple[int, ...] = (pygame.K_q, pygame.K_ESCAPE)
"""Keys that close the game."""
