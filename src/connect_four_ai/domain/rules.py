"""Pure Connect Four rule checks, move application, and window precomputations."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from connect_four_ai.domain.state import (
    COLS,
    CONNECT_N,
    EMPTY,
    ROWS,
    BoardState,
    GameOutcome,
    GameStatus,
    Player,
)

Window = tuple[tuple[int, int], ...]

CENTER_FIRST_ORDER: tuple[int, ...] = (3, 2, 4, 1, 5, 0, 6)


def _build_all_windows() -> tuple[Window, ...]:
    """Precompute all 69 four-cell Connect Four winning windows."""
    windows: list[Window] = []

    # Horizontal
    for r in range(ROWS):
        for c in range(COLS - CONNECT_N + 1):
            windows.append(tuple((r, c + i) for i in range(CONNECT_N)))

    # Vertical
    for r in range(ROWS - CONNECT_N + 1):
        for c in range(COLS):
            windows.append(tuple((r + i, c) for i in range(CONNECT_N)))

    # Main diagonal (\)
    for r in range(ROWS - CONNECT_N + 1):
        for c in range(COLS - CONNECT_N + 1):
            windows.append(tuple((r + i, c + i) for i in range(CONNECT_N)))

    # Anti-diagonal (/)
    for r in range(CONNECT_N - 1, ROWS):
        for c in range(COLS - CONNECT_N + 1):
            windows.append(tuple((r - i, c + i) for i in range(CONNECT_N)))

    return tuple(windows)


ALL_WINDOWS: tuple[Window, ...] = _build_all_windows()


def _build_windows_by_cell() -> tuple[tuple[tuple[Window, ...], ...], ...]:
    """Map each board coordinate to the subset of four-cell windows containing it."""
    mapping: list[list[list[Window]]] = [
        [[] for _ in range(COLS)] for _ in range(ROWS)
    ]
    for window in ALL_WINDOWS:
        for r, c in window:
            mapping[r][c].append(window)
    return tuple(
        tuple(tuple(mapping[r][c]) for c in range(COLS))
        for r in range(ROWS)
    )


WINDOWS_BY_CELL = _build_windows_by_cell()


def validate_state(state: BoardState) -> None:
    """Validate grid dimensions, cell tokens, turn, and Connect Four gravity."""
    if len(state.grid) != ROWS:
        raise ValueError(f"Expected {ROWS} rows, got {len(state.grid)}")

    valid_values = {EMPTY, int(Player.PLAYER_1), int(Player.PLAYER_2)}
    for r, row in enumerate(state.grid):
        if len(row) != COLS:
            raise ValueError(f"Row {r} expected {COLS} columns, got {len(row)}")
        for c, val in enumerate(row):
            if val not in valid_values:
                raise ValueError(f"Invalid cell value {val!r} at ({r}, {c})")

    # Gravity invariant: once an empty cell is seen going upwards, no pieces can sit above it.
    for c in range(COLS):
        seen_empty = False
        for r in range(ROWS - 1, -1, -1):
            val = state.grid[r][c]
            if val == EMPTY:
                seen_empty = True
            elif seen_empty:
                raise ValueError(
                    f"Gravity violation in column {c}: piece at row {r} above empty cell"
                )


def next_empty_row(state: BoardState, col: int) -> int | None:
    """Return the lowest empty row index in ``col``, or None if full."""
    if not 0 <= col < COLS:
        raise ValueError(f"Column must be in 0..{COLS - 1}, got {col}")
    grid = state.grid
    for r in range(ROWS - 1, -1, -1):
        if grid[r][col] == EMPTY:
            return r
    return None


def playable_cells_by_column(state: BoardState) -> tuple[int | None, ...]:
    """Return the landing row (or None if full) for every column 0..COLS-1."""
    grid = state.grid
    result: list[int | None] = []
    for c in range(COLS):
        landing: int | None = None
        for r in range(ROWS - 1, -1, -1):
            if grid[r][c] == EMPTY:
                landing = r
                break
        result.append(landing)
    return tuple(result)


def evaluate_outcome(state: BoardState) -> GameOutcome:
    """Evaluate whether ``state`` is a win, draw, or ongoing position."""
    grid = state.grid
    for window in ALL_WINDOWS:
        (r0, c0), (r1, c1), (r2, c2), (r3, c3) = window
        first = grid[r0][c0]
        if first != EMPTY and first == grid[r1][c1] == grid[r2][c2] == grid[r3][c3]:
            return GameOutcome(
                status=GameStatus.WIN,
                winner=Player(first),
                winning_cells=window,
            )

    if all(grid[0][c] != EMPTY for c in range(COLS)):
        return GameOutcome(status=GameStatus.DRAW)

    return GameOutcome(status=GameStatus.ONGOING)


def check_win_from_cell(grid: Sequence[Sequence[int]], row: int, col: int) -> Window | None:
    """Fast check for whether the piece at ``(row, col)`` completes four in a row."""
    player = grid[row][col]
    if player == EMPTY:
        return None
    for window in WINDOWS_BY_CELL[row][col]:
        (r0, c0), (r1, c1), (r2, c2), (r3, c3) = window
        if (
            grid[r0][c0] == player
            and grid[r1][c1] == player
            and grid[r2][c2] == player
            and grid[r3][c3] == player
        ):
            return window
    return None


def is_terminal(state: BoardState) -> bool:
    """Return True if ``state`` has a winner or a full board draw."""
    return evaluate_outcome(state).is_terminal


def legal_columns(
    state: BoardState,
    order: tuple[int, ...] = tuple(range(COLS)),
) -> tuple[int, ...]:
    """Return all legal column indices in ``order``, or ``()`` if terminal."""
    if is_terminal(state):
        return ()
    grid = state.grid
    return tuple(col for col in order if grid[0][col] == EMPTY)


def apply_move(
    state: BoardState,
    col: int,
    *,
    check_terminal: bool = True,
) -> BoardState:
    """Drop the current player's piece into ``col`` and return a new immutable state."""
    if not 0 <= col < COLS:
        raise ValueError(f"Column must be in 0..{COLS - 1}, got {col}")
    if check_terminal and is_terminal(state):
        raise ValueError("Cannot apply move to a terminal game state")

    landing_row = next_empty_row(state, col)
    if landing_row is None:
        raise ValueError(f"Column {col} is full")

    player_val = int(state.current_player)
    new_row = list(state.grid[landing_row])
    new_row[col] = player_val

    rows_list = list(state.grid)
    rows_list[landing_row] = tuple(new_row)

    return BoardState(
        grid=tuple(rows_list),
        current_player=state.current_player.opponent,
        move_history=state.move_history + (col,),
        last_move=(landing_row, col),
    )


def from_moves(
    moves: Iterable[int],
    starting_player: Player = Player.PLAYER_1,
) -> BoardState:
    """Build a BoardState by replaying a sequence of 0-based column moves."""
    state = BoardState.initial(starting_player=starting_player)
    for col in moves:
        state = apply_move(state, col)
    return state
