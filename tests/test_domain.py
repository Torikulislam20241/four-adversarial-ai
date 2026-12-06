"""Unit tests for Connect Four domain state and rules."""

import pytest

from connect_four_ai.domain import (
    ALL_WINDOWS,
    COLS,
    ROWS,
    BoardState,
    GameStatus,
    Player,
    apply_move,
    evaluate_outcome,
    from_moves,
    legal_columns,
    next_empty_row,
    validate_state,
)


def test_initial_board_and_window_count() -> None:
    state = BoardState.initial()
    assert len(state.grid) == ROWS
    assert all(len(row) == COLS for row in state.grid)
    assert state.current_player is Player.PLAYER_1
    assert state.move_count == 0
    assert len(ALL_WINDOWS) == 69
    assert legal_columns(state) == (0, 1, 2, 3, 4, 5, 6)


def test_gravity_and_immutability() -> None:
    s0 = BoardState.initial()
    s1 = apply_move(s0, 3)
    s2 = apply_move(s1, 3)

    # Original board remains untouched
    assert s0.cell(5, 3) == 0
    assert s1.cell(5, 3) == int(Player.PLAYER_1)
    assert s1.cell(4, 3) == 0
    assert s2.cell(4, 3) == int(Player.PLAYER_2)
    assert s2.last_move == (4, 3)
    assert s2.move_history == (3, 3)
    assert s2.current_player is Player.PLAYER_1
    validate_state(s2)


def test_full_column_and_bounds_validation() -> None:
    state = BoardState.initial()
    for _ in range(ROWS):
        state = apply_move(state, 0)
    assert state.is_column_full(0)
    assert next_empty_row(state, 0) is None
    assert 0 not in legal_columns(state)

    with pytest.raises(ValueError, match="full"):
        apply_move(state, 0)
    with pytest.raises(ValueError, match="Column must be"):
        apply_move(state, 7)


@pytest.mark.parametrize(
    "moves",
    [
        # Horizontal win on bottom row: P1 plays 0,1,2,3; P2 plays 0,1,2
        [0, 0, 1, 1, 2, 2, 3],
        # Vertical win in column 3: P1 plays 3 four times; P2 plays 4 three times
        [3, 4, 3, 4, 3, 4, 3],
        # Positive slope diagonal (/): bottom-left (5,0) -> (2,3)
        [0, 1, 1, 2, 3, 2, 2, 3, 3, 5, 3],
        # Negative slope diagonal (\): (2,0) -> (5,3)
        [3, 2, 2, 1, 0, 1, 1, 0, 0, 5, 0],
    ],
)
def test_win_detection_all_directions(moves: list[int]) -> None:
    state = from_moves(moves)
    outcome = evaluate_outcome(state)
    assert outcome.status is GameStatus.WIN
    assert outcome.winner is Player.PLAYER_1
    assert len(outcome.winning_cells) == 4
    assert legal_columns(state) == ()
    with pytest.raises(ValueError, match="terminal"):
        apply_move(state, 6)


def test_draw_detection() -> None:
    # Construct a valid 6x7 full board without any 4-in-a-row:
    # Alternating blocks of 2 horizontally and shifted across rows.
    # Rows (top=0 to bottom=5):
    # r0: X X O O X X O
    # r1: O O X X O O X
    # r2: X X O O X X O
    # r3: O O X X O O X
    # r4: X O X O X O X  <- wait let's check verticals!
    # Let's build a verified draw grid directly and validate gravity & draw.
    p1, p2 = int(Player.PLAYER_1), int(Player.PLAYER_2)
    grid = (
        (p1, p1, p2, p2, p1, p1, p2),
        (p2, p2, p1, p1, p2, p2, p1),
        (p1, p1, p2, p2, p1, p1, p2),
        (p2, p2, p1, p1, p2, p2, p1),
        (p2, p1, p1, p2, p2, p1, p1),
        (p1, p2, p2, p1, p1, p2, p2),
    )
    state = BoardState(grid=grid, current_player=Player.PLAYER_1, move_history=(0,) * 42)
    validate_state(state)
    outcome = evaluate_outcome(state)
    assert outcome.status is GameStatus.DRAW
    assert outcome.winner is None
    assert legal_columns(state) == ()


def test_validate_state_rejects_floating_piece() -> None:
    grid = (
        (0, 0, 0, 0, 0, 0, 0),
        (0, 0, 0, 0, 0, 0, 0),
        (0, 0, 0, 1, 0, 0, 0),
        (0, 0, 0, 0, 0, 0, 0),
        (0, 0, 0, 0, 0, 0, 0),
        (0, 0, 0, 0, 0, 0, 0),
    )
    with pytest.raises(ValueError, match="Gravity violation"):
        validate_state(BoardState(grid=grid))
