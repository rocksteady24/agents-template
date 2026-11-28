"""Tetromino shapes, rotation maths and the standard 7-bag randomiser.

This module is pure logic: it produces *board coordinates* and knows nothing
about surfaces, fonts or the board grid class.  The only game import is
:mod:`settings` (geometry + colours), so there is no circular-import risk.

Coordinate system
-----------------
Rows grow downwards, columns grow to the right.  A piece stores an ``origin``
(``row``/``col``) plus a set of local ``(row, col)`` offsets inside a square
bounding box of ``size`` cells.  Absolute board coordinates are therefore
``(row + offset_row, col + offset_col)``.  ``row`` lives in the full grid
space, which includes the ``settings.HIDDEN_ROWS`` spawn rows above the
visible field.
"""

from __future__ import annotations

import random
from typing import Dict, Iterable, List, NamedTuple, Optional, Sequence, Tuple

import settings

Cell = Tuple[int, int]

ROTATE_CW: int = 1
"""Direction value for a clockwise rotation."""

ROTATE_CCW: int = -1
"""Direction value for a counter-clockwise rotation."""

TETROMINO_KINDS: Tuple[str, ...] = ("I", "O", "T", "S", "Z", "J", "L")
"""All seven tetromino letters in their canonical bag order."""


class ShapeDef(NamedTuple):
    """Base (spawn orientation) definition of one tetromino.

    Attributes:
        size: Side length of the square bounding box the piece rotates in.
        cells: Occupied ``(row, col)`` offsets inside that box.
    """

    size: int
    cells: Tuple[Cell, ...]


#: Spawn orientation of every tetromino, keyed by its letter.
#:
#: The offsets are given for a ``size x size`` square box; rotation is done
#: generically inside that box so no pre-computed rotation tables are needed.
SHAPES: Dict[str, ShapeDef] = {
    # . . . .
    # I I I I
    # . . . .
    # . . . .
    "I": ShapeDef(size=4, cells=((1, 0), (1, 1), (1, 2), (1, 3))),
    # O O
    # O O
    "O": ShapeDef(size=2, cells=((0, 0), (0, 1), (1, 0), (1, 1))),
    # . T .
    # T T T
    "T": ShapeDef(size=3, cells=((0, 1), (1, 0), (1, 1), (1, 2))),
    # . S S
    # S S .
    "S": ShapeDef(size=3, cells=((0, 1), (0, 2), (1, 0), (1, 1))),
    # Z Z .
    # . Z Z
    "Z": ShapeDef(size=3, cells=((0, 0), (0, 1), (1, 1), (1, 2))),
    # J . .
    # J J J
    "J": ShapeDef(size=3, cells=((0, 0), (1, 0), (1, 1), (1, 2))),
    # . . L
    # L L L
    "L": ShapeDef(size=3, cells=((0, 2), (1, 0), (1, 1), (1, 2))),
}


# ---------------------------------------------------------------------------
# Shape helpers
# ---------------------------------------------------------------------------
def normalize_kind(kind: str) -> str:
    """Return the upper-case letter for ``kind``.

    Raises:
        ValueError: If ``kind`` is not one of the seven tetrominoes.
    """
    letter = str(kind).upper()
    if letter not in SHAPES:
        raise ValueError(f"Unknown tetromino kind: {kind!r}")
    return letter


def shape_size(kind: str) -> int:
    """Return the bounding-box side length used to rotate ``kind``."""
    return SHAPES[normalize_kind(kind)].size


def base_offsets(kind: str) -> Tuple[Cell, ...]:
    """Return the spawn-orientation ``(row, col)`` offsets of ``kind``."""
    return SHAPES[normalize_kind(kind)].cells


def rotate_offsets(
    offsets: Iterable[Cell],
    size: int,
    direction: int = ROTATE_CW,
) -> Tuple[Cell, ...]:
    """Rotate ``offsets`` inside a ``size x size`` box, without mutating them.

    Args:
        offsets: Local ``(row, col)`` offsets to rotate.
        size: Side length of the square bounding box.
        direction: ``ROTATE_CW`` (+1) or ``ROTATE_CCW`` (-1).  ``0`` returns
            the offsets unchanged.

    Returns:
        A new tuple of rotated offsets.

    Note:
        Clockwise maps ``(r, c) -> (c, size - 1 - r)``; counter-clockwise maps
        ``(r, c) -> (size - 1 - c, r)``.
    """
    cells = tuple(offsets)
    if direction > 0:
        return tuple((c, size - 1 - r) for r, c in cells)
    if direction < 0:
        return tuple((size - 1 - c, r) for r, c in cells)
    return cells


def local_bounds(offsets: Sequence[Cell]) -> Tuple[int, int, int, int]:
    """Return ``(min_row, min_col, max_row, max_col)`` of ``offsets``."""
    rows = [r for r, _ in offsets]
    cols = [c for _, c in offsets]
    return min(rows), min(cols), max(rows), max(cols)


def bounds_size(offsets: Sequence[Cell]) -> Tuple[int, int]:
    """Return the ``(width, height)`` in cells of the occupied ``offsets``."""
    min_r, min_c, max_r, max_c = local_bounds(offsets)
    return max_c - min_c + 1, max_r - min_r + 1


# ---------------------------------------------------------------------------
# Spawning
# ---------------------------------------------------------------------------
def spawn_position(kind: str) -> Tuple[int, int]:
    """Return the ``(row, col)`` origin where ``kind`` should spawn.

    The filled area of the piece is centred horizontally inside the playfield
    and its lowest filled row is aligned with the last hidden spawn row, so the
    piece appears at the top of the field (inside ``settings.HIDDEN_ROWS``)
    and then falls into view.

    Args:
        kind: Tetromino letter.

    Returns:
        ``(row, col)`` origin in full grid space (hidden rows included).
    """
    shape = SHAPES[normalize_kind(kind)]
    min_r, min_c, max_r, max_c = local_bounds(shape.cells)
    piece_width = max_c - min_c + 1

    # Centre the occupied cells, then shift so that local column 0 lands
    # right where the piece needs it.
    col = (settings.GRID_COLS - piece_width) // 2 - min_c

    # Bottom-align the piece with the hidden spawn area so nothing is lost
    # above the grid (never used rows stay unused).
    row = settings.HIDDEN_ROWS - 1 - max_r if settings.HIDDEN_ROWS else -min_r
    row = max(-min_r, row)

    return row, col


def create_piece(kind: str) -> "Tetromino":
    """Create a new :class:`Tetromino` of ``kind`` at its spawn position."""
    row, col = spawn_position(kind)
    return Tetromino(kind, row=row, col=col)


# ---------------------------------------------------------------------------
# Tetromino
# ---------------------------------------------------------------------------
class Tetromino:
    """A falling (or previewed) tetromino.

    Attributes:
        kind: One of ``"I"``, ``"O"``, ``"T"``, ``"S"``, ``"Z"``, ``"J"``,
            ``"L"``.
        size: Side length of the square bounding box used for rotation.
        offsets: Current local ``(row, col)`` offsets inside that box.
        row: Row of the piece origin in full grid space.
        col: Column of the piece origin in full grid space.
        rotation: Rotation index in ``0..3`` (``0`` is the spawn orientation).
        color: Fill colour taken from :data:`settings.COLOR`.
    """

    __slots__ = ("kind", "size", "offsets", "row", "col", "rotation", "color")

    def __init__(
        self,
        kind: str,
        row: Optional[int] = None,
        col: Optional[int] = None,
    ) -> None:
        letter = normalize_kind(kind)
        shape = SHAPES[letter]

        self.kind: str = letter
        self.size: int = shape.size
        self.offsets: Tuple[Cell, ...] = shape.cells
        self.rotation: int = 0
        self.color: Tuple[int, int, int] = settings.COLOR.get(
            letter, settings.FALLBACK_COLOR
        )

        spawn_row, spawn_col = spawn_position(letter)
        self.row: int = spawn_row if row is None else int(row)
        self.col: int = spawn_col if col is None else int(col)

    # -- geometry ----------------------------------------------------------
    def cells(
        self,
        row: Optional[int] = None,
        col: Optional[int] = None,
        offsets: Optional[Sequence[Cell]] = None,
    ) -> List[Cell]:
        """Return the absolute board coordinates occupied by the piece.

        Args:
            row: Origin row override (defaults to the piece's own row).
            col: Origin column override (defaults to the piece's own column).
            offsets: Local offsets override (defaults to the current ones).

        Returns:
            A list of ``(row, col)`` tuples in board space, ordered like
            ``offsets``.
        """
        base_row = self.row if row is None else row
        base_col = self.col if col is None else col
        current = self.offsets if offsets is None else offsets
        return [(base_row + r, base_col + c) for r, c in current]

    def rotated_offsets(self, direction: int = ROTATE_CW) -> Tuple[Cell, ...]:
        """Return the offsets after a rotation, **without mutating** the piece.

        Used for collision tests, wall kicks and ghost previews.

        Args:
            direction: ``ROTATE_CW`` (+1) or ``ROTATE_CCW`` (-1).

        Returns:
            The rotated offsets (the current ones for the symmetric ``O``).
        """
        if self.kind == "O" or direction == 0:
            return self.offsets
        return rotate_offsets(self.offsets, self.size, direction)

    def rotate(self, direction: int = ROTATE_CW) -> None:
        """Rotate the piece in place (no-op for ``O`` and ``direction == 0``)."""
        if self.kind == "O" or direction == 0:
            return
        self.offsets = self.rotated_offsets(direction)
        self.rotation = (self.rotation + (1 if direction > 0 else -1)) % 4

    def move(self, dr: int = 0, dc: int = 0) -> None:
        """Translate the piece origin by ``dr`` rows and ``dc`` columns."""
        self.row += int(dr)
        self.col += int(dc)

    def copy(self) -> "Tetromino":
        """Return an independent copy (used for ghosts and previews)."""
        clone = Tetromino(self.kind, row=self.row, col=self.col)
        clone.offsets = self.offsets
        clone.rotation = self.rotation
        return clone

    # -- bounding boxes ----------------------------------------------------
    def local_bounds(
        self, offsets: Optional[Sequence[Cell]] = None
    ) -> Tuple[int, int, int, int]:
        """Return ``(min_row, min_col, max_row, max_col)`` of the offsets."""
        return local_bounds(self.offsets if offsets is None else offsets)

    def bounds(
        self,
        row: Optional[int] = None,
        col: Optional[int] = None,
        offsets: Optional[Sequence[Cell]] = None,
    ) -> Tuple[int, int, int, int]:
        """Return the absolute ``(min_row, min_col, max_row, max_col)``."""
        min_r, min_c, max_r, max_c = self.local_bounds(offsets)
        base_row = self.row if row is None else row
        base_col = self.col if col is None else col
        return (base_row + min_r, base_col + min_c, base_row + max_r, base_col + max_c)

    def width(self, offsets: Optional[Sequence[Cell]] = None) -> int:
        """Return the width in cells of the filled area."""
        return bounds_size(self.offsets if offsets is None else offsets)[0]

    def height(self, offsets: Optional[Sequence[Cell]] = None) -> int:
        """Return the height in cells of the filled area."""
        return bounds_size(self.offsets if offsets is None else offsets)[1]

    @property
    def min_row(self) -> int:
        """Topmost board row touched by the piece."""
        return self.bounds()[0]

    @property
    def max_row(self) -> int:
        """Bottommost board row touched by the piece."""
        return self.bounds()[2]

    @property
    def min_col(self) -> int:
        """Leftmost board column touched by the piece."""
        return self.bounds()[1]

    @property
    def max_col(self) -> int:
        """Rightmost board column touched by the piece."""
        return self.bounds()[3]

    # -- dunder ------------------------------------------------------------
    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return (
            f"Tetromino(kind={self.kind!r}, row={self.row}, col={self.col}, "
            f"rotation={self.rotation})"
        )


# ---------------------------------------------------------------------------
# Randomiser
# ---------------------------------------------------------------------------
class BagRandomizer:
    """Standard 7-bag randomiser.

    Every bag contains each of the seven tetrominoes exactly once in random
    order; a new bag is shuffled as soon as the current one runs out.  Passing
    a ``seed`` makes the sequence fully deterministic, which is handy for tests
    and for reproducible games.
    """

    def __init__(
        self,
        seed: Optional[int] = None,
        kinds: Sequence[str] = TETROMINO_KINDS,
    ) -> None:
        self._rng = random.Random(seed)
        self._kinds: Tuple[str, ...] = tuple(kinds)
        self._bag: List[str] = []
        self._refill()

    def _refill(self) -> None:
        """Shuffle a fresh, full bag (called whenever the bag runs dry)."""
        self._bag = list(self._kinds)
        self._rng.shuffle(self._bag)

    def next_kind(self) -> str:
        """Pop the next tetromino letter out of the bag."""
        if not self._bag:
            self._refill()
        return self._bag.pop()

    def next_piece(self) -> Tetromino:
        """Return a new :class:`Tetromino` spawned at the top centre."""
        return create_piece(self.next_kind())

    @property
    def remaining(self) -> int:
        """Number of pieces left in the current bag."""
        return len(self._bag)

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"BagRandomizer(remaining={self.remaining})"
