"""Board state, collision tests, line clearing and scoring.

This module is *pure game logic*: it never blits a surface, never loads a
font and never reads an event, so it can be unit-tested without creating a
display.  The only imports are :mod:`settings` (geometry and scoring
constants) and :mod:`tetromino` (piece geometry).

Coordinate system
-----------------
Rows grow downwards and columns grow to the right, exactly like
:mod:`tetromino`.  The grid holds ``rows + hidden_rows`` rows: the first
``hidden_rows`` rows are the invisible spawn buffer above the playfield,
the remaining ``rows`` rows are the visible part.  An empty cell is
``None``; a locked cell stores the tetromino letter (``"I"``, ``"O"``,
``"T"``, ``"S"``, ``"Z"``, ``"J"`` or ``"L"``).
"""

from __future__ import annotations

from typing import List, Optional, Sequence, Tuple, TypeAlias

import settings
from tetromino import ROTATE_CW, Tetromino

Cell: TypeAlias = Tuple[int, int]
"""Absolute ``(row, col)`` coordinate in full grid space."""

CellValue: TypeAlias = Optional[str]
"""Content of one cell: ``None`` (empty) or a tetromino letter."""

Grid: TypeAlias = List[List[CellValue]]
"""The playfield: ``total_rows`` rows of ``cols`` cells each."""

KICK_OFFSETS: Tuple[Cell, ...] = (
    (0, 0),
    (0, -1),
    (0, 1),
    (0, -2),
    (0, 2),
    (-1, 0),
    (-1, -1),
    (-1, 1),
    (-2, 0),
)
"""Wall-kick ``(dr, dc)`` displacements tried in order by ``try_rotate``."""


# ---------------------------------------------------------------------------
# Board
# ---------------------------------------------------------------------------
class Board:
    """The playfield grid plus every collision and line-clear operation.

    The class owns the locked cells only; the falling piece stays a
    :class:`tetromino.Tetromino` that is passed in on every call.  This
    keeps the board free of any game-loop state and makes every operation
    easy to test.

    Args:
        cols: Number of columns (defaults to :data:`settings.GRID_COLS`).
        rows: Number of *visible* rows (defaults to
            :data:`settings.GRID_ROWS`).  The grid is built with
            ``rows + hidden_rows`` rows in total.
        hidden_rows: Size of the invisible spawn buffer above the visible
            field (defaults to :data:`settings.HIDDEN_ROWS`).

    Attributes:
        cols: Number of columns of the playfield.
        rows: Number of visible rows.
        hidden_rows: Number of invisible spawn rows at the top.
        total_rows: ``rows + hidden_rows``, the number of grid rows.
        grid: The locked cells, row-major, ``total_rows`` x ``cols``.
        last_lock_above_visible: ``True`` when the most recent
            :meth:`lock_piece` wrote at least one cell above the visible
            field (or tried to write a cell above the whole grid).
    """

    def __init__(
        self,
        cols: int = settings.GRID_COLS,
        rows: int = settings.GRID_ROWS,
        hidden_rows: int = settings.HIDDEN_ROWS,
    ) -> None:
        self.cols: int = int(cols)
        self.rows: int = int(rows)
        self.hidden_rows: int = int(hidden_rows)
        self.total_rows: int = self.rows + self.hidden_rows
        self.grid: Grid = []
        self.last_lock_above_visible: bool = False
        self.reset()

    # -- lifecycle ---------------------------------------------------------
    def reset(self) -> None:
        """Empty the grid and forget the previous lock-out flag."""
        self.grid = [[None] * self.cols for _ in range(self.total_rows)]
        self.last_lock_above_visible = False

    # -- raw cell access ---------------------------------------------------
    def is_inside(self, row: int, col: int) -> bool:
        """Return ``True`` when ``(row, col)`` is a real grid coordinate.

        The hidden spawn rows count as inside the grid; negative rows (above
        the ceiling) and columns outside ``0 .. cols - 1`` do not.
        """
        return 0 <= row < self.total_rows and 0 <= col < self.cols

    def is_empty(self, row: int, col: int) -> bool:
        """Return ``True`` when the cell is inside the grid and empty."""
        return self.is_inside(row, col) and self.grid[row][col] is None

    def cell(self, row: int, col: int) -> CellValue:
        """Return the content of ``(row, col)``, or ``None`` if outside."""
        if not self.is_inside(row, col):
            return None
        return self.grid[row][col]

    def set_cell(self, row: int, col: int, value: CellValue) -> bool:
        """Write ``value`` into ``(row, col)``.

        Returns:
            ``True`` if the cell was written, ``False`` when the coordinate
            lies outside the grid (the write is then silently skipped).
        """
        if not self.is_inside(row, col):
            return False
        self.grid[row][col] = value
        return True

    def occupied_cells(self) -> List[Cell]:
        """Return every locked ``(row, col)`` coordinate in row-major order."""
        return [
            (row, col)
            for row in range(self.total_rows)
            for col in range(self.cols)
            if self.grid[row][col] is not None
        ]

    # -- placement / collision --------------------------------------------
    def is_valid_position(
        self,
        piece: Tetromino,
        row: Optional[int] = None,
        col: Optional[int] = None,
        offsets: Optional[Sequence[Cell]] = None,
    ) -> bool:
        """Return ``True`` when ``piece`` may legally occupy that position.

        A position is legal when every absolute cell of the piece

        * lies inside the horizontal range ``0 .. cols - 1``,
        * lies above the floor (``cell_row < total_rows``) and
        * does not overlap an already locked (non-``None``) cell.

        Cells with ``row < 0`` (above the ceiling) are tolerated because
        they cannot overlap a locked cell, which lets a piece rotate and
        exist partially above the field during a late spawn.

        Args:
            piece: The piece to test.
            row: Origin row override (defaults to ``piece.row``).
            col: Origin column override (defaults to ``piece.col``).
            offsets: Local offset override, e.g. the rotated offsets.
        """
        for cell_row, cell_col in piece.cells(
            row=row, col=col, offsets=offsets
        ):
            if cell_col < 0 or cell_col >= self.cols:
                return False
            if cell_row >= self.total_rows:
                return False
            if cell_row < 0:
                continue
            if self.grid[cell_row][cell_col] is not None:
                return False
        return True

    def can_place(self, piece: Tetromino) -> bool:
        """Return ``True`` when the piece fits at its current position."""
        return self.is_valid_position(piece)

    def is_spawn_blocked(self, piece: Tetromino) -> bool:
        """Return ``True`` when the piece cannot sit where it currently is.

        The game loop calls this right after spawning a piece: a blocked
        spawn means the stack has reached the spawn area (game over).
        """
        return not self.is_valid_position(piece)

    def lock_piece(self, piece: Tetromino) -> List[Cell]:
        """Write ``piece`` into the grid and return the cells written.

        Cells that fall outside the grid are skipped; cells above the
        visible field (inside the hidden rows, or even above the ceiling)
        are recorded in :attr:`last_lock_above_visible` so the caller can
        detect a lock-out game over.

        Returns:
            The ``(row, col)`` coordinates that were written, in the order
            of the piece offsets.
        """
        written: List[Cell] = []
        above_visible = False
        kind = piece.kind
        for row, col in piece.cells():
            if row < self.hidden_rows:
                above_visible = True
            if not self.set_cell(row, col, kind):
                continue
            written.append((row, col))
        self.last_lock_above_visible = above_visible
        return written

    # -- movement ----------------------------------------------------------
    def try_move(self, piece: Tetromino, dr: int, dc: int) -> bool:
        """Translate ``piece`` by ``(dr, dc)`` when the result is legal.

        Returns:
            ``True`` if the piece moved, ``False`` (piece untouched) if the
            target position is blocked.
        """
        row = piece.row + int(dr)
        col = piece.col + int(dc)
        if not self.is_valid_position(piece, row=row, col=col):
            return False
        piece.row = row
        piece.col = col
        return True

    def try_soft_drop(self, piece: Tetromino) -> bool:
        """Move ``piece`` down by one row.

        Returns:
            ``True`` if the piece fell, ``False`` when it is already resting.
        """
        return self.try_move(piece, 1, 0)

    def try_rotate(
        self, piece: Tetromino, direction: int = ROTATE_CW
    ) -> bool:
        """Rotate ``piece`` in place, applying wall kicks when necessary.

        The rotation itself comes from
        :meth:`tetromino.Tetromino.rotated_offsets`, i.e. a generic
        rotation inside the square bounding box.  For the ``I`` piece that
        box rotation drifts by one row: the spawn bar fills local row 1 of
        its ``4 x 4`` box while the rotated bar fills local rows ``0 .. 3``,
        so a bare rotation next to the floor overlaps it by up to two rows.
        The kick sequence :data:`KICK_OFFSETS` contains the vertical shifts
        ``(-1, 0)`` and ``(-2, 0)``, so this method resolves the drift
        instead of failing on it.

        Args:
            piece: The piece to rotate.
            direction: ``tetromino.ROTATE_CW`` (+1) or
                ``tetromino.ROTATE_CCW`` (-1).

        Returns:
            ``True`` when a kick position was legal and applied, ``False``
            when every kick failed; in that case the piece is left exactly
            as it was.
        """
        rotated = piece.rotated_offsets(direction)
        for kick_row, kick_col in KICK_OFFSETS:
            row = piece.row + kick_row
            col = piece.col + kick_col
            if not self.is_valid_position(
                piece, row=row, col=col, offsets=rotated
            ):
                continue
            piece.offsets = rotated
            piece.row = row
            piece.col = col
            step = 0 if direction == 0 else (1 if direction > 0 else -1)
            piece.rotation = (piece.rotation + step) % 4
            return True
        return False

    # -- dropping ----------------------------------------------------------
    def drop_distance(self, piece: Tetromino) -> int:
        """Return how many rows ``piece`` can fall straight down.

        The piece itself is not modified.  The result is ``0`` when the
        piece cannot move down at all, which is also the sensible answer for
        an already blocked piece.
        """
        distance = 0
        while self.is_valid_position(piece, row=piece.row + distance + 1):
            distance += 1
        return distance

    def hard_drop(self, piece: Tetromino) -> int:
        """Return the hard-drop distance for ``piece`` (rows it would fall).

        Implementation note: this only *measures* the drop.  The piece is
        neither moved nor locked - the caller applies the translation
        (``piece.move(distance, 0)``), awards the hard-drop score and calls
        :meth:`lock_piece` afterwards.
        """
        return self.drop_distance(piece)

    def ghost_position(self, piece: Tetromino) -> Cell:
        """Return the ``(row, col)`` origin where ``piece`` would land.

        Used by the UI to draw the ghost / landing indicator.
        """
        return piece.row + self.drop_distance(piece), piece.col

    # -- line clearing -----------------------------------------------------
    def full_rows(self) -> List[int]:
        """Return the indices of all completely filled rows."""
        return [
            index
            for index, row in enumerate(self.grid)
            if all(value is not None for value in row)
        ]

    def clear_lines(self) -> int:
        """Remove every full row and pad the top with empty rows.

        Returns:
            The number of rows removed (``0`` to ``4`` in practice).

        Note:
            Clearing also forgets :attr:`last_lock_above_visible`, because
            emptying rows may have resolved the lock-out that set it.
        """
        full = self.full_rows()
        if not full:
            return 0
        full_set = set(full)
        remaining = [
            row
            for index, row in enumerate(self.grid)
            if index not in full_set
        ]
        empty = [[None] * self.cols for _ in range(len(full))]
        self.grid = empty + remaining
        self.last_lock_above_visible = False
        return len(full)

    # -- game over ---------------------------------------------------------
    def is_topout(self) -> bool:
        """Return ``True`` when the stack has reached the spawn buffer.

        The board is topped out when the most recent lock wrote cells above
        the visible field or when any hidden row currently holds a locked
        cell.  A freshly spawned piece does *not* trigger this: it sits in
        the hidden rows without being locked, so the buffer stays empty
        until the stack really reaches it.

        Combine with :meth:`is_spawn_blocked` for the full game-over check
        used by the game loop.
        """
        if self.last_lock_above_visible:
            return True
        for row in self.grid[: self.hidden_rows]:
            if any(value is not None for value in row):
                return True
        return False

    # -- dunder ------------------------------------------------------------
    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return (
            f"Board(cols={self.cols}, rows={self.rows}, "
            f"hidden_rows={self.hidden_rows}, "
            f"cells={len(self.occupied_cells())})"
        )


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
class Scoring:
    """Score, level and cleared-line counter of a running game.

    Kept apart from :class:`Board` so the UI can read a single object for
    the HUD and so the rules can be tuned in :mod:`settings` only.

    Attributes:
        score: Accumulated points.
        level: Current level, 1-based.
        lines_cleared: Total number of cleared rows.
    """

    def __init__(self) -> None:
        self.score: int = 0
        self.level: int = 1
        self.lines_cleared: int = 0

    def reset(self) -> None:
        """Return score, level and line counter to their initial values."""
        self.score = 0
        self.level = 1
        self.lines_cleared = 0

    def add_line_clear(self, num_lines: int) -> bool:
        """Score a simultaneous clear of ``num_lines`` rows.

        The points come from :func:`settings.score_for_lines` using the
        level that was active *before* the clear.  The cleared rows are
        counted and the level is recomputed from ``lines_cleared``.

        Args:
            num_lines: Number of rows cleared at once (``0`` to ``4``).

        Returns:
            ``True`` when this clear advanced the level, else ``False``.
        """
        if num_lines <= 0:
            return False
        self.score += settings.score_for_lines(num_lines, self.level)
        self.lines_cleared += int(num_lines)
        previous_level = self.level
        self.level = self.lines_cleared // settings.LINES_PER_LEVEL + 1
        return self.level > previous_level

    def add_soft_drop(self, cells: int) -> None:
        """Award the soft-drop points for ``cells`` rows descended."""
        if cells <= 0:
            return
        self.score += int(cells) * settings.SOFT_DROP_POINTS

    def add_hard_drop(self, cells: int) -> None:
        """Award the hard-drop points for ``cells`` rows descended."""
        if cells <= 0:
            return
        self.score += int(cells) * settings.HARD_DROP_POINTS

    def gravity_interval(self) -> float:
        """Return the seconds per cell for the current level."""
        return settings.get_gravity_interval(self.level)

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return (
            f"Scoring(score={self.score}, level={self.level}, "
            f"lines_cleared={self.lines_cleared})"
        )
