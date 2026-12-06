"""Immutable Connect Four board state and outcome types."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum

ROWS: int = 6
COLS: int = 7
CONNECT_N: int = 4
EMPTY: int = 0


class Player(IntEnum):
    """Represents one of the two Connect Four players."""

    PLAYER_1 = 1
    PLAYER_2 = 2

    @property
    def opponent(self) -> Player:
        """Return the opposing player."""
        return Player.PLAYER_2 if self is Player.PLAYER_1 else Player.PLAYER_1

    @property
    def token(self) -> str:
        """Return a single-character board display token."""
        return "X" if self is Player.PLAYER_1 else "O"

    @property
    def display_name(self) -> str:
        """Return a human-readable player label."""
        return "Player 1" if self is Player.PLAYER_1 else "Player 2"


class GameStatus(str, Enum):
    """Lifecycle status of a Connect Four position."""

    ONGOING = "ongoing"
    WIN = "win"
    DRAW = "draw"


@dataclass(frozen=True, slots=True)
class GameOutcome:
    """Terminal or ongoing outcome computed from a board position."""

    status: GameStatus
    winner: Player | None = None
    winning_cells: tuple[tuple[int, int], ...] = ()

    @property
    def is_terminal(self) -> bool:
        """Return True if the game has ended in a win or draw."""
        return self.status is not GameStatus.ONGOING


@dataclass(frozen=True, slots=True)
class BoardState:
    """Immutable 6x7 Connect Four board state.

    Row index 0 is the top row and row index ``ROWS - 1`` (5) is the bottom row.
    """

    grid: tuple[tuple[int, ...], ...]
    current_player: Player = Player.PLAYER_1
    move_history: tuple[int, ...] = ()
    last_move: tuple[int, int] | None = None

    @classmethod
    def initial(cls, starting_player: Player = Player.PLAYER_1) -> BoardState:
        """Create an empty 6x7 starting board."""
        empty_row = (EMPTY,) * COLS
        return cls(
            grid=(empty_row,) * ROWS,
            current_player=starting_player,
            move_history=(),
            last_move=None,
        )

    @property
    def move_count(self) -> int:
        """Return the number of half-moves (plies) played so far."""
        return len(self.move_history)

    def cell(self, row: int, col: int) -> int:
        """Return the occupant value at ``(row, col)``."""
        return self.grid[row][col]

    def is_column_full(self, col: int) -> bool:
        """Return True if the top cell of ``col`` is already occupied."""
        return self.grid[0][col] != EMPTY

    def to_ascii(self) -> str:
        """Render the board as an ASCII diagram for logs and debugging."""
        symbols = {EMPTY: ".", int(Player.PLAYER_1): "X", int(Player.PLAYER_2): "O"}
        lines = [
            " ".join(symbols[cell] for cell in row)
            for row in self.grid
        ]
        lines.append("-" * (COLS * 2 - 1))
        lines.append(" ".join(str(col) for col in range(COLS)))
        return "\n".join(lines)
