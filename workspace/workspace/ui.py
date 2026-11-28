"""Presentation layer for the Tetris game.

This module is **pure presentation**.  It reads geometry, colours and font
sizes from :mod:`settings` and shape/bounds information from
:mod:`tetromino`, then paints everything onto an existing
:class:`pygame.Surface`.

It deliberately contains no game rules: no collision tests, no line
clearing, no gravity or timing, no event handling and no mutation of the
state object it is handed.  ``main.py`` owns the loop and simply calls the
:class:`Renderer` methods (or the single :meth:`Renderer.draw_frame`
shortcut) once per frame.

Coordinate contract
-------------------
Board rows live in *full grid space*: the ``settings.HIDDEN_ROWS`` spawn
rows above the visible field are part of the numbering.  Every drawing
helper subtracts the configured hidden-row count before painting, so cells
that sit in the spawn buffer are simply clipped away instead of appearing
above the playfield.

Usage
-----
>>> renderer = Renderer(screen)                # once, at start-up
>>> renderer.draw_frame(game_state)            # every frame

Or, composed by hand::

>>> renderer.draw_background()
>>> renderer.draw_playfield_grid()
>>> renderer.draw_ghost(piece, ghost_row, ghost_col)
>>> renderer.draw_piece(piece)
>>> renderer.draw_next_preview(state.next_piece)
>>> renderer.draw_hud(state.scoring)
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Dict, Optional, Tuple

import pygame

import settings
import tetromino

__all__ = [
    "BLOCK_GAP",
    "BLOCK_RADIUS",
    "CARD_RADIUS",
    "PADDING",
    "Renderer",
    "cell_color",
    "darken",
    "draw_block",
    "format_stat",
    "get_font",
    "lighten",
    "piece_color",
    "piece_offsets",
    "stat_value",
    "with_alpha",
]

Color = Tuple[int, int, int]
RGBA = Tuple[int, int, int, int]
Cell = Tuple[int, int]

# ---------------------------------------------------------------------------
# Layout / styling constants (multiples of the 8px spacing rhythm)
# ---------------------------------------------------------------------------
PADDING: int = 8
"""Base spacing unit; every gap in the layout is a multiple of it."""

CARD_RADIUS: int = 10
"""Corner radius of the playfield, sidebar and inner panels."""

BLOCK_RADIUS: int = max(3, settings.CELL_SIZE // 6)
"""Corner radius of a single settled/active block."""

BLOCK_GAP: int = 1
"""Pixel inset applied to every block so the grid reads through."""

LIGHT_MIX: float = 0.34
"""How much white is mixed into a colour for the top-left bevel."""

DARK_MIX: float = 0.34
"""How much black is mixed into a colour for the bottom-right shade."""

GHOST_FILL_ALPHA: int = 55
"""Alpha of the ghost piece fill."""

GHOST_EDGE_ALPHA: int = 150
"""Alpha of the ghost piece outline."""

BORDER_WIDTH: int = 2
"""Width of card borders and ghost outlines in pixels."""

EMPTY_MARKERS: Tuple[str, ...] = ("", ".", " ", "_")
"""Strings that a board may use to mean "this cell is empty"."""

SCORE_KEYS: Tuple[str, ...] = ("score", "total_score", "points", "total")
"""Attribute/mapping names that may hold the current score."""

LEVEL_KEYS: Tuple[str, ...] = ("level",)
"""Attribute/mapping names that may hold the current level."""

LINES_KEYS: Tuple[str, ...] = ("lines", "lines_cleared", "total_lines")
"""Attribute/mapping names that may hold the cleared-line count."""


# ---------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------
def _clamp(value: float) -> int:
    """Clamp ``value`` into a valid 0..255 colour channel."""
    return max(0, min(255, int(round(value))))


def _rgb(color: Sequence[int]) -> Color:
    """Return ``color`` truncated (and padded) to an opaque RGB triple."""
    channels = [int(channel) for channel in color[:3]]
    while len(channels) < 3:
        channels.append(255)
    return channels[0], channels[1], channels[2]


def with_alpha(color: Sequence[int], alpha: int) -> RGBA:
    """Return ``color`` as an RGBA tuple with ``alpha`` clamped to 0..255."""
    red, green, blue = _rgb(color)
    return red, green, blue, max(0, min(255, int(alpha)))


def _mix(color: Sequence[int], target: Color, amount: float) -> Color:
    """Blend ``color`` towards ``target`` by ``amount`` (0..1)."""
    red, green, blue = _rgb(color)
    tgt_r, tgt_g, tgt_b = target
    return (
        _clamp(red + (tgt_r - red) * amount),
        _clamp(green + (tgt_g - green) * amount),
        _clamp(blue + (tgt_b - blue) * amount),
    )


def lighten(color: Sequence[int], amount: float = LIGHT_MIX) -> Color:
    """Return a lighter variant of ``color`` (bevel highlight)."""
    return _mix(color, (255, 255, 255), amount)


def darken(color: Sequence[int], amount: float = DARK_MIX) -> Color:
    """Return a darker variant of ``color`` (bevel shade)."""
    return _mix(color, (0, 0, 0), amount)


# ---------------------------------------------------------------------------
# Font handling
# ---------------------------------------------------------------------------
_FONT_NAMES: str = "dejavusans,freesans,liberationsans,arial,helvetica"
"""Preferred system fonts, in fallback order (comma separated)."""

_FONT_CACHE: Dict[Tuple[int, bool], pygame.font.Font] = {}
"""Cached fonts keyed by ``(size, bold)``; fonts are never rebuilt."""


def get_font(size: int, bold: bool = False) -> pygame.font.Font:
    """Return a cached font of ``size`` pixels, bold when requested.

    A system font from :data:`_FONT_NAMES` is preferred; if it is missing
    (or the font module misbehaves) the pygame default font is used, so the
    game always renders something readable.

    Args:
        size: Font height in pixels.
        bold: Whether the bold face should be requested.

    Returns:
        A ready-to-use :class:`pygame.font.Font` instance.
    """
    key = (int(size), bool(bold))
    cached = _FONT_CACHE.get(key)
    if cached is not None:
        return cached

    if not pygame.font.get_init():
        pygame.font.init()

    font: Optional[pygame.font.Font] = None
    try:
        font = pygame.font.SysFont(_FONT_NAMES, key[0], bold=key[1])
    except Exception:  # pragma: no cover - platform specific failure
        font = None
    if font is None:  # pragma: no cover - only on broken installations
        font = pygame.font.Font(None, key[0])

    _FONT_CACHE[key] = font
    return font


# ---------------------------------------------------------------------------
# Block / cell / piece helpers
# ---------------------------------------------------------------------------
def draw_block(
    surface: pygame.Surface,
    x: int,
    y: int,
    size: int,
    color: Sequence[int],
    radius: int = BLOCK_RADIUS,
) -> pygame.Rect:
    """Draw one modern, bevelled block.

    The block is a rounded rectangle filled with ``color``, with a light
    highlight along its top/left edge and a darker shade along its
    bottom/right edge.  No shadows are used, so the cost stays low.

    Args:
        surface: Target surface.
        x: Left pixel coordinate.
        y: Top pixel coordinate.
        size: Side length in pixels (the block is square).
        color: Base fill colour (RGB or RGBA; alpha is ignored).
        radius: Corner radius in pixels.

    Returns:
        The rectangle that was painted.
    """
    rect = pygame.Rect(int(x), int(y), int(size), int(size))
    if rect.width <= 0 or rect.height <= 0:
        return rect

    short_side = min(rect.width, rect.height)
    corner = max(0, min(int(radius), short_side // 2))
    fill = _rgb(color)
    pygame.draw.rect(surface, fill, rect, border_radius=corner)

    pad = max(1, short_side // 8)
    inner = rect.inflate(-2 * pad, -2 * pad)
    if inner.width <= 0 or inner.height <= 0:
        return rect

    thickness = max(1, min(inner.width, inner.height) // 8)
    bevel = max(1, corner // 2)
    highlight = lighten(fill)
    shade = darken(fill)

    pygame.draw.rect(
        surface,
        highlight,
        pygame.Rect(inner.x, inner.y, inner.width, thickness),
        border_radius=bevel,
    )
    pygame.draw.rect(
        surface,
        highlight,
        pygame.Rect(inner.x, inner.y, thickness, inner.height),
        border_radius=bevel,
    )
    pygame.draw.rect(
        surface,
        shade,
        pygame.Rect(
            inner.x,
            inner.bottom - thickness,
            inner.width,
            thickness,
        ),
        border_radius=bevel,
    )
    pygame.draw.rect(
        surface,
        shade,
        pygame.Rect(
            inner.right - thickness,
            inner.y,
            thickness,
            inner.height,
        ),
        border_radius=bevel,
    )
    return rect


def cell_color(cell: Any) -> Optional[Color]:
    """Return the colour of a settled ``cell``, or ``None`` when empty.

    Empty cells are ``None``, ``False``, ``0`` or a blank marker such as
    ``"."``.  Filled cells may be a tetromino letter, an RGB(A) tuple, or an
    object exposing ``kind`` / ``color``, so the renderer keeps working with
    whatever the board happens to store.

    Args:
        cell: A single grid cell.

    Returns:
        The RGB fill colour, or ``None`` if nothing should be drawn.
    """
    if cell is None or cell is False:
        return None
    if isinstance(cell, str):
        if cell in EMPTY_MARKERS:
            return None
        return settings.COLOR.get(cell.upper(), settings.FALLBACK_COLOR)
    if isinstance(cell, (tuple, list)):
        channels = [int(channel) for channel in cell]
        if len(channels) >= 3:
            return channels[0], channels[1], channels[2]
        return None
    kind = getattr(cell, "kind", None)
    if isinstance(kind, str):
        return settings.COLOR.get(kind.upper(), settings.FALLBACK_COLOR)
    color = getattr(cell, "color", None)
    if isinstance(color, (tuple, list)) and len(color) >= 3:
        channels = [int(channel) for channel in color]
        return channels[0], channels[1], channels[2]
    return None


def piece_color(piece: Any) -> Color:
    """Return the fill colour of ``piece`` (a letter or a tetromino)."""
    kind = getattr(piece, "kind", None)
    if isinstance(kind, str):
        return settings.COLOR.get(kind.upper(), settings.FALLBACK_COLOR)
    return cell_color(piece) or settings.FALLBACK_COLOR


def piece_offsets(piece: Any) -> Tuple[Cell, ...]:
    """Return the local ``(row, col)`` offsets of ``piece``.

    Accepts a live :class:`tetromino.Tetromino` (uses its current offsets)
    as well as a plain tetromino letter (uses the spawn orientation from
    :data:`tetromino.SHAPES`).  Unknown input yields an empty tuple so the
    caller can simply skip drawing.

    Args:
        piece: A tetromino object or a tetromino letter.

    Returns:
        A tuple of ``(row, col)`` offsets, possibly empty.
    """
    offsets = getattr(piece, "offsets", None)
    if offsets is not None:
        return tuple((int(row), int(col)) for row, col in offsets)
    kind = getattr(piece, "kind", None)
    letter = kind if isinstance(kind, str) else piece
    if isinstance(letter, str):
        shape = tetromino.SHAPES.get(letter.upper())
        if shape is not None:
            return shape.cells
    return ()


def format_stat(value: Any) -> str:
    """Format a HUD number with thousands separators (best effort)."""
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return str(value)


def stat_value(
    source: Any,
    names: Sequence[str],
    default: int = 0,
) -> int:
    """Read the first available integer stat from ``source``.

    ``source`` may be ``None``, a mapping or any object with attributes; the
    first name in ``names`` that resolves to a usable value wins.  Every
    lookup is defensive so the UI never crashes on a partially built state.

    Args:
        source: Scoring object, mapping or ``None``.
        names: Candidate attribute/mapping keys, in priority order.
        default: Value returned when nothing usable is found.

    Returns:
        The stat as an ``int``.
    """
    if source is None:
        return default
    for name in names:
        if isinstance(source, Mapping):
            raw = source.get(name)
        else:
            raw = getattr(source, name, None)
        if raw is None:
            continue
        if callable(raw):
            try:
                raw = raw()
            except TypeError:
                continue
        try:
            return int(raw)
        except (TypeError, ValueError):
            return default
    return default


def _state_get(
    state: Any,
    names: Sequence[str],
    default: Any = None,
) -> Any:
    """Return the first non-``None`` field of ``state`` named in ``names``."""
    if state is None:
        return default
    for name in names:
        if isinstance(state, Mapping):
            if name in state and state[name] is not None:
                return state[name]
        else:
            value = getattr(state, name, None)
            if value is not None:
                return value
    return default


def _ghost_origin(state: Any) -> Tuple[Any, Any]:
    """Return the ``(row, col)`` ghost origin stored on ``state``, if any."""
    row = _state_get(state, ("ghost_row", "ghost_y"))
    col = _state_get(state, ("ghost_col", "ghost_x"))
    if row is None or col is None:
        ghost = _state_get(state, ("ghost", "ghost_position"))
        if isinstance(ghost, (tuple, list)) and len(ghost) >= 2:
            row, col = ghost[0], ghost[1]
    return row, col


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------
class Renderer:
    """Draws the whole game onto a single surface.

    The renderer is constructed once.  All layout rectangles and fonts are
    computed/cached up front so a frame never allocates a font, and the
    translucent layers (ghost, overlays) reuse cached ``SRCALPHA`` surfaces.

    Attributes:
        surface: The display surface everything is painted on.
        playfield_rect: Pixel rect of the visible playfield.
        sidebar_rect: Pixel rect of the HUD / preview column.
        next_rect: Rect of the "NEXT" card inside the sidebar.
        hud_rect: Rect of the score/level/lines card.
        controls_rect: Rect of the controls hint block.
        cell_size: Pixel size of one grid cell.
        preview_cell: Pixel size of one preview-grid cell.
    """

    CONTROL_LINES: Tuple[str, ...] = (
        "ARROWS   move / rotate",
        "Z / X    rotate CCW / CW",
        "SPACE    hard drop",
        "P        pause",
        "R        restart",
    )
    """Small muted hints printed at the bottom of the sidebar."""

    PREVIEW_COLS: int = 4
    """Preview grid width in cells (wide enough for the I piece)."""

    PREVIEW_ROWS: int = 4
    """Preview grid height in cells."""

    HUD_LABELS: Tuple[str, ...] = ("SCORE", "LEVEL", "LINES")
    """Labels of the three HUD rows, top to bottom."""

    def __init__(self, surface: pygame.Surface) -> None:
        """Cache fonts and pre-compute every layout rectangle.

        Args:
            surface: The pygame surface to draw on (usually the display).
        """
        self.surface: pygame.Surface = surface
        self.screen_rect: pygame.Rect = surface.get_rect()
        self.padding: int = PADDING
        self.cell_size: int = settings.CELL_SIZE

        self.playfield_rect: pygame.Rect = pygame.Rect(
            settings.PLAYFIELD_X,
            settings.PLAYFIELD_Y,
            settings.PLAYFIELD_WIDTH,
            settings.PLAYFIELD_HEIGHT,
        )
        self.sidebar_rect: pygame.Rect = pygame.Rect(
            settings.SIDEBAR_X,
            settings.MARGIN,
            settings.SIDEBAR_WIDTH,
            settings.PLAYFIELD_HEIGHT,
        )

        # Fonts are created exactly once and reused for every frame.
        self.font_label: pygame.font.Font = get_font(
            settings.FONT_HUD_LABEL
        )
        self.font_value: pygame.font.Font = get_font(
            settings.FONT_HUD_VALUE, bold=True
        )
        self.font_title: pygame.font.Font = get_font(
            settings.FONT_TITLE, bold=True
        )
        self.font_overlay: pygame.font.Font = get_font(
            settings.FONT_OVERLAY, bold=True
        )
        self.font_small: pygame.font.Font = get_font(settings.FONT_SMALL)

        self.preview_cell: int = 0
        self.next_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.hud_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.controls_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._alpha_cache: Dict[Tuple[int, int], pygame.Surface] = {}

        self._compute_layout()

    # -- layout ------------------------------------------------------------
    def _compute_layout(self) -> None:
        """Derive the sidebar sub-panels from the configured sidebar rect."""
        pad = self.padding
        sidebar = self.sidebar_rect
        inner_width = sidebar.width - 2 * pad
        slot = (inner_width - 2 * pad) // self.PREVIEW_COLS
        self.preview_cell = max(6, min(self.cell_size, slot))

        label_height = self.font_label.get_height()
        preview_height = self.PREVIEW_ROWS * self.preview_cell
        next_height = pad * 2 + label_height + pad + preview_height
        self.next_rect = pygame.Rect(
            sidebar.x, sidebar.y, sidebar.width, next_height
        )

        line_height = self.font_small.get_height() + 2
        controls_height = pad * 2 + line_height * len(self.CONTROL_LINES)
        controls_top = sidebar.bottom - controls_height
        self.controls_rect = pygame.Rect(
            sidebar.x, controls_top, sidebar.width, controls_height
        )

        value_height = self.font_value.get_height()
        row_height = label_height + 2 + value_height + pad
        hud_top = self.next_rect.bottom + pad * 2
        hud_height = pad * 2 + row_height * len(self.HUD_LABELS)
        room = controls_top - hud_top - 2 * pad
        self.hud_rect = pygame.Rect(
            sidebar.x, hud_top, sidebar.width, max(0, min(hud_height, room))
        )

    # -- low level drawing helpers -----------------------------------------
    def font(self, size: int, bold: bool = False) -> pygame.font.Font:
        """Return the cached font for ``size`` / ``bold``."""
        return get_font(size, bold)

    def cell_rect(self, visible_row: int, col: int) -> pygame.Rect:
        """Return the pixel rect of a *visible* grid cell.

        The rect is inset by :data:`BLOCK_GAP` so the playfield grid stays
        visible between neighbouring blocks.
        """
        size = self.cell_size - 2 * BLOCK_GAP
        return pygame.Rect(
            self.playfield_rect.x + col * self.cell_size + BLOCK_GAP,
            self.playfield_rect.y + visible_row * self.cell_size + BLOCK_GAP,
            size,
            size,
        )

    @staticmethod
    def in_view(visible_row: int, col: int) -> bool:
        """Return ``True`` when the cell lies inside the visible grid."""
        return (
            0 <= visible_row < settings.GRID_ROWS
            and 0 <= col < settings.GRID_COLS
        )

    def draw_text(
        self,
        text: Any,
        size: int,
        color: Sequence[int],
        pos: Tuple[int, int],
        anchor: str = "topleft",
        bold: bool = False,
    ) -> pygame.Rect:
        """Blit ``text`` and return the rectangle it occupies.

        Args:
            text: Anything convertible to ``str``.
            size: Font size in pixels.
            color: Text colour (RGB or RGBA; alpha is ignored).
            pos: Position in pixels.
            anchor: Any :class:`pygame.Rect` anchor name, e.g. ``"center"``,
                ``"midtop"`` or ``"midright"``.
            bold: Whether to use the bold face.

        Returns:
            The rect the text was drawn into.
        """
        image = get_font(size, bold).render(str(text), True, _rgb(color))
        rect = image.get_rect(**{anchor: (int(pos[0]), int(pos[1]))})
        self.surface.blit(image, rect)
        return rect

    def _draw_cell(
        self,
        visible_row: int,
        col: int,
        color: Sequence[int],
        radius: int = BLOCK_RADIUS,
    ) -> None:
        """Draw one block at a visible grid position (clipped)."""
        if not self.in_view(visible_row, col):
            return
        rect = self.cell_rect(visible_row, col)
        draw_block(self.surface, rect.x, rect.y, rect.width, color, radius)

    def _draw_card(self, rect: pygame.Rect) -> None:
        """Fill ``rect`` as an inner panel with a subtle border."""
        pygame.draw.rect(
            self.surface, settings.BACKGROUND, rect, border_radius=CARD_RADIUS
        )
        pygame.draw.rect(
            self.surface,
            settings.BORDER,
            rect,
            width=BORDER_WIDTH,
            border_radius=CARD_RADIUS,
        )

    def _alpha_layer(self, size: Tuple[int, int]) -> pygame.Surface:
        """Return a cleared, cached ``SRCALPHA`` surface of ``size``."""
        key = (max(1, int(size[0])), max(1, int(size[1])))
        layer = self._alpha_cache.get(key)
        if layer is None:
            layer = pygame.Surface(key, pygame.SRCALPHA)
            self._alpha_cache[key] = layer
        layer.fill((0, 0, 0, 0))
        return layer

    def _dim(self, color: Sequence[int], rect: pygame.Rect) -> None:
        """Blit a translucent ``color`` layer over ``rect``."""
        alpha = int(color[3]) if len(color) >= 4 else 255
        layer = self._alpha_layer(rect.size)
        layer.fill(with_alpha(color, alpha))
        self.surface.blit(layer, rect.topleft)

    # -- background & grid -------------------------------------------------
    def draw_background(self) -> None:
        """Clear the window and draw the playfield and sidebar cards."""
        self.surface.fill(settings.BACKGROUND)
        for card in (self.playfield_rect, self.sidebar_rect):
            pygame.draw.rect(
                self.surface,
                settings.PLAYFIELD_BG,
                card,
                border_radius=CARD_RADIUS,
            )
            pygame.draw.rect(
                self.surface,
                settings.BORDER,
                card,
                width=BORDER_WIDTH,
                border_radius=CARD_RADIUS,
            )

    def draw_playfield_grid(self) -> None:
        """Draw the subtle inner grid lines of the playfield."""
        field = self.playfield_rect
        for col in range(1, settings.GRID_COLS):
            x = field.x + col * self.cell_size
            pygame.draw.line(
                self.surface,
                settings.GRID_LINE,
                (x, field.y),
                (x, field.bottom - 1),
            )
        for row in range(1, settings.GRID_ROWS):
            y = field.y + row * self.cell_size
            pygame.draw.line(
                self.surface,
                settings.GRID_LINE,
                (field.x, y),
                (field.right - 1, y),
            )

    # -- board, piece, ghost ----------------------------------------------
    def draw_board(
        self,
        grid: Optional[Sequence[Sequence[Any]]],
        hidden_rows: int = settings.HIDDEN_ROWS,
    ) -> None:
        """Draw the settled blocks, skipping the hidden spawn rows.

        Args:
            grid: Row-major grid of cells in *full* grid space; empty cells
                are ``None``.  May be empty or ``None``.
            hidden_rows: Number of leading spawn rows in ``grid`` that must
                not be drawn.
        """
        if not grid:
            return
        hidden = max(0, int(hidden_rows))
        rows_total = len(grid)
        for visible_row in range(settings.GRID_ROWS):
            grid_row = hidden + visible_row
            if grid_row >= rows_total:
                break
            row_cells = grid[grid_row]
            if not row_cells:
                continue
            limit = min(settings.GRID_COLS, len(row_cells))
            for col in range(limit):
                color = cell_color(row_cells[col])
                if color is None:
                    continue
                self._draw_cell(visible_row, col, color)

    def draw_piece(
        self,
        piece: Any,
        row_offset: int = settings.HIDDEN_ROWS,
    ) -> None:
        """Draw the active tetromino.

        Args:
            piece: A :class:`tetromino.Tetromino` (anything exposing
                ``cells()`` plus ``kind``/``color`` works) or ``None``.
            row_offset: Hidden rows to subtract from the piece's board rows
                so it lands on the visible field.  ``0`` means the piece
                already uses visible-row numbering.
        """
        if piece is None:
            return
        color = piece_color(piece)
        offset = int(row_offset)
        cells_method = getattr(piece, "cells", None)
        if not callable(cells_method):
            return
        for row, col in cells_method():
            self._draw_cell(row - offset, col, color)

    def draw_ghost(
        self,
        piece: Any,
        ghost_row: Any,
        ghost_col: Any,
        row_offset: int = settings.HIDDEN_ROWS,
    ) -> None:
        """Draw the translucent landing indicator of the active piece.

        Args:
            piece: The active tetromino (its shape is reused) or ``None``.
            ghost_row: Ghost origin row in full grid space, or ``None``.
            ghost_col: Ghost origin column in full grid space, or ``None``.
            row_offset: Hidden rows to subtract before painting.
        """
        if piece is None or ghost_row is None or ghost_col is None:
            return
        cells_method = getattr(piece, "cells", None)
        if not callable(cells_method):
            return

        offset = int(row_offset)
        radius = max(2, BLOCK_RADIUS)
        fill = with_alpha(settings.GHOST, GHOST_FILL_ALPHA)
        edge = with_alpha(settings.GHOST, GHOST_EDGE_ALPHA)
        layer = self._alpha_layer(self.playfield_rect.size)

        drawn = False
        cells = cells_method(row=int(ghost_row), col=int(ghost_col))
        for row, col in cells:
            visible_row = row - offset
            if not self.in_view(visible_row, col):
                continue
            local = self.cell_rect(visible_row, col).move(
                -self.playfield_rect.x, -self.playfield_rect.y
            )
            pygame.draw.rect(layer, fill, local, border_radius=radius)
            pygame.draw.rect(
                layer,
                edge,
                local,
                width=BORDER_WIDTH,
                border_radius=radius,
            )
            drawn = True
        if drawn:
            self.surface.blit(layer, self.playfield_rect.topleft)

    # -- sidebar -----------------------------------------------------------
    def draw_next_preview(self, next_piece: Any) -> None:
        """Draw the "NEXT" card with the upcoming piece centred in a grid.

        The piece is centred on its *actual* local bounds, so a 4-wide ``I``
        and a 2x2 ``O`` both look centred instead of hugging one edge.
        """
        rect = self.next_rect
        if rect.width <= 0 or rect.height <= 0:
            return
        self._draw_card(rect)
        pad = self.padding
        self.draw_text(
            "NEXT",
            settings.FONT_HUD_LABEL,
            settings.ACCENT,
            (rect.x + pad, rect.y + pad),
            bold=True,
        )

        cell = self.preview_cell
        grid_width = self.PREVIEW_COLS * cell
        grid_height = self.PREVIEW_ROWS * cell
        area_top = rect.y + pad + self.font_label.get_height() + pad
        area_height = rect.bottom - pad - area_top
        grid_rect = pygame.Rect(
            rect.centerx - grid_width // 2,
            area_top + max(0, (area_height - grid_height) // 2),
            grid_width,
            grid_height,
        )
        self._draw_preview_grid(grid_rect, cell)

        offsets = piece_offsets(next_piece)
        if not offsets:
            return
        min_row, min_col, max_row, max_col = tetromino.local_bounds(offsets)
        width_cells = max_col - min_col + 1
        height_cells = max_row - min_row + 1
        color = piece_color(next_piece)
        radius = max(2, cell // 6)
        origin_x = grid_rect.centerx - (width_cells * cell) // 2
        origin_y = grid_rect.centery - (height_cells * cell) // 2
        for row, col in offsets:
            x = origin_x + (col - min_col) * cell + BLOCK_GAP
            y = origin_y + (row - min_row) * cell + BLOCK_GAP
            draw_block(
                self.surface, x, y, cell - 2 * BLOCK_GAP, color, radius
            )

    def _draw_preview_grid(
        self,
        grid_rect: pygame.Rect,
        cell: int,
    ) -> None:
        """Draw a faint reference grid behind the next-piece preview."""
        for col in range(1, self.PREVIEW_COLS):
            x = grid_rect.x + col * cell
            pygame.draw.line(
                self.surface,
                settings.GRID_LINE,
                (x, grid_rect.y),
                (x, grid_rect.bottom - 1),
            )
        for row in range(1, self.PREVIEW_ROWS):
            y = grid_rect.y + row * cell
            pygame.draw.line(
                self.surface,
                settings.GRID_LINE,
                (grid_rect.x, y),
                (grid_rect.right - 1, y),
            )

    def draw_hud(self, scoring: Any = None) -> None:
        """Draw the score/level/lines panel plus the controls hint block.

        Args:
            scoring: Object or mapping exposing ``score``, ``level`` and
                ``lines`` (common aliases are accepted) or ``None``.
        """
        self.draw_stats(scoring)
        self.draw_controls()

    def draw_stats(self, scoring: Any = None) -> None:
        """Draw only the SCORE / LEVEL / LINES card."""
        rect = self.hud_rect
        if rect.width <= 0 or rect.height <= 0:
            return
        self._draw_card(rect)

        values = (
            stat_value(scoring, SCORE_KEYS),
            stat_value(scoring, LEVEL_KEYS, default=1),
            stat_value(scoring, LINES_KEYS),
        )
        pad = self.padding
        label_height = self.font_label.get_height()
        value_height = self.font_value.get_height()
        y = rect.y + pad
        for index, label in enumerate(self.HUD_LABELS):
            if y + label_height + value_height > rect.bottom - pad:
                break
            self.draw_text(
                label,
                settings.FONT_HUD_LABEL,
                settings.TEXT_SECONDARY,
                (rect.x + pad, y),
                bold=True,
            )
            y += label_height + 2
            self.draw_text(
                format_stat(values[index]),
                settings.FONT_HUD_VALUE,
                settings.ACCENT,
                (rect.x + pad, y),
                bold=True,
            )
            y += value_height + pad
            last = index == len(self.HUD_LABELS) - 1
            if not last and y < rect.bottom - pad:
                line_y = y - pad // 2
                pygame.draw.line(
                    self.surface,
                    settings.GRID_LINE,
                    (rect.x + pad, line_y),
                    (rect.right - pad, line_y),
                )

    def draw_controls(self) -> None:
        """Draw the compact, muted control hints at the sidebar bottom."""
        rect = self.controls_rect
        if rect.width <= 0 or rect.height <= 0:
            return
        pad = self.padding
        line_height = self.font_small.get_height() + 2
        y = rect.y + pad
        for line in self.CONTROL_LINES:
            self.draw_text(
                line,
                settings.FONT_SMALL,
                settings.TEXT_SECONDARY,
                (rect.x + pad, y),
            )
            y += line_height

    # -- overlays ----------------------------------------------------------
    def draw_pause_overlay(self) -> None:
        """Dim the whole window and show the "PAUSED" title."""
        self._dim(settings.PAUSE_OVERLAY, self.screen_rect)
        pad = self.padding
        center_x, center_y = self.screen_rect.center
        self.draw_text(
            "PAUSED",
            settings.FONT_OVERLAY,
            settings.TEXT_PRIMARY,
            (center_x, center_y - pad * 3),
            anchor="center",
            bold=True,
        )
        self.draw_text(
            "press P to resume",
            settings.FONT_HUD_LABEL,
            settings.TEXT_SECONDARY,
            (center_x, center_y + pad * 3),
            anchor="center",
        )

    def draw_game_over_overlay(self, scoring: Any = None) -> None:
        """Dim the playfield and show the final score and restart hint.

        Args:
            scoring: Object or mapping with the final score, or ``None``.
        """
        rect = self.playfield_rect
        self._dim(settings.GAMEOVER_OVERLAY, rect)
        pad = self.padding
        center_x = rect.centerx
        center_y = rect.centery
        self.draw_text(
            "GAME OVER",
            settings.FONT_OVERLAY,
            settings.TEXT_PRIMARY,
            (center_x, center_y - pad * 6),
            anchor="center",
            bold=True,
        )
        self.draw_text(
            "FINAL SCORE",
            settings.FONT_HUD_LABEL,
            settings.TEXT_SECONDARY,
            (center_x, center_y - pad),
            anchor="center",
            bold=True,
        )
        self.draw_text(
            format_stat(stat_value(scoring, SCORE_KEYS)),
            settings.FONT_HUD_VALUE,
            settings.ACCENT,
            (center_x, center_y + pad * 3),
            anchor="center",
            bold=True,
        )
        self.draw_text(
            "R restart  \u2022  Q quit",
            settings.FONT_SMALL,
            settings.TEXT_SECONDARY,
            (center_x, rect.bottom - pad * 5),
            anchor="center",
        )

    # -- composition -------------------------------------------------------
    def draw_frame(self, state: Any = None) -> None:
        """Draw one complete frame from a game-state object.

        The state may be a mapping or any object; the following fields are
        read (all optional, with aliases):

        * ``grid`` -- settled cells in full grid space (or a board object
          exposing ``grid``/``cells`` and ``hidden_rows``)
        * ``hidden_rows`` -- spawn rows to skip
          (default ``settings.HIDDEN_ROWS``)
        * ``piece`` -- the active tetromino
        * ``ghost_row`` / ``ghost_col`` -- the landing position
        * ``next_piece`` -- the upcoming tetromino
        * ``scoring`` -- score/level/lines source
        * ``paused`` -- draw the pause overlay
        * ``game_over`` -- draw the game-over overlay

        Args:
            state: The game state, or ``None`` for an empty frame.
        """
        self.draw_background()
        self.draw_playfield_grid()

        grid = _state_get(state, ("grid", "board"))
        hidden_rows = _state_get(
            state, ("hidden_rows",), settings.HIDDEN_ROWS
        )
        if grid is not None and not isinstance(grid, (list, tuple)):
            cells = getattr(grid, "grid", None) or getattr(
                grid, "cells", None
            )
            hidden_rows = getattr(grid, "hidden_rows", hidden_rows)
            grid = cells
        if isinstance(grid, (list, tuple)):
            self.draw_board(grid, hidden_rows)

        piece = _state_get(state, ("piece", "current_piece", "active_piece"))
        if piece is not None:
            ghost_row, ghost_col = _ghost_origin(state)
            if ghost_row is not None and ghost_col is not None:
                self.draw_ghost(piece, ghost_row, ghost_col, hidden_rows)
            self.draw_piece(piece, hidden_rows)

        self.draw_next_preview(_state_get(state, ("next_piece", "next")))

        scoring = _state_get(
            state, ("scoring", "score", "stats", "scoreboard")
        )
        self.draw_hud(scoring)

        if _state_get(state, ("paused", "is_paused"), False):
            self.draw_pause_overlay()
        if _state_get(state, ("game_over", "is_game_over", "over"), False):
            self.draw_game_over_overlay(scoring)

    def render_all(self, state: Any = None) -> None:
        """Alias of :meth:`draw_frame` for call sites preferring that name."""
        self.draw_frame(state)
