"""Unit tests for minimax alpha-beta search, terminal ordering, and tie preservation."""

import random

import pytest

from connect_four_ai.ai import (
    HEURISTICS,
    WIN_SCORE,
    AgentConfig,
    ConnectFourAgent,
    minimax_search,
)
from connect_four_ai.domain import (
    CENTER_FIRST_ORDER,
    BoardState,
    GameStatus,
    Player,
    apply_move,
    evaluate_outcome,
    from_moves,
    legal_columns,
)


def _naive_reference_minimax(
    state: BoardState,
    heuristic,
    depth: int,
    maximizing_player: Player,
    ply: int,
    alpha: int,
    beta: int,
) -> int:
    """Reference minimax using pure immutable apply_move for equivalence verification."""
    outcome = evaluate_outcome(state)
    if outcome.status is GameStatus.WIN:
        return WIN_SCORE - ply if outcome.winner is maximizing_player else -WIN_SCORE + ply
    if outcome.status is GameStatus.DRAW:
        return 0
    if depth == 0:
        return int(heuristic(state, maximizing_player))

    if state.current_player is maximizing_player:
        best = -10_000_000
        for col in legal_columns(state, order=CENTER_FIRST_ORDER):
            val = _naive_reference_minimax(
                apply_move(state, col),
                heuristic,
                depth - 1,
                maximizing_player,
                ply + 1,
                alpha,
                beta,
            )
            best = max(best, val)
            alpha = max(alpha, best)
            if alpha >= beta:
                break
        return best

    best = 10_000_000
    for col in legal_columns(state, order=CENTER_FIRST_ORDER):
        val = _naive_reference_minimax(
            apply_move(state, col),
            heuristic,
            depth - 1,
            maximizing_player,
            ply + 1,
            alpha,
            beta,
        )
        best = min(best, val)
        beta = min(beta, best)
        if alpha >= beta:
            break
    return best


@pytest.mark.parametrize("heuristic_name", list(HEURISTICS))
def test_fast_search_matches_naive_reference_score(heuristic_name: str) -> None:
    rng = random.Random(42)
    heuristic = HEURISTICS[heuristic_name]
    for _ in range(5):
        state = BoardState.initial()
        for _ in range(rng.randint(3, 10)):
            cols = legal_columns(state)
            if not cols:
                break
            state = apply_move(state, rng.choice(cols))
        if evaluate_outcome(state).is_terminal:
            continue

        result = minimax_search(state, heuristic, depth=3)
        expected_best = max(
            _naive_reference_minimax(
                apply_move(state, col),
                heuristic,
                2,
                state.current_player,
                1,
                -10_000_000,
                10_000_000,
            )
            for col in legal_columns(state, order=CENTER_FIRST_ORDER)
        )
        assert result.score == expected_best


@pytest.mark.parametrize("heuristic_name", list(HEURISTICS))
def test_search_takes_immediate_win_and_blocks_opponent_threat(heuristic_name: str) -> None:
    heuristic = HEURISTICS[heuristic_name]

    # P1 has 0, 1, 2 on bottom row and can win immediately in col 3
    win_state = from_moves([0, 0, 1, 1, 2, 2])
    res_win = minimax_search(win_state, heuristic, depth=3)
    assert res_win.column == 3
    assert res_win.score == WIN_SCORE - 1

    # P1 played 0, 1, 2; P2 played 6, 6, 5; now P2 to move MUST block col 3
    block_state = from_moves([0, 6, 1, 6, 2])
    res_block = minimax_search(block_state, heuristic, depth=3)
    assert res_block.column == 3


def test_faster_win_preferred_over_slower_win() -> None:
    # P1 can win immediately on col 3 (ply 1 -> WIN_SCORE - 1) OR play elsewhere
    state = from_moves([0, 6, 1, 6, 2, 5])
    res = minimax_search(state, HEURISTICS["window_material"], depth=4)
    assert res.column == 3
    assert res.score == WIN_SCORE - 1
    assert res.tied_best_columns == (3,)


def test_root_tie_preservation_and_no_false_ties() -> None:
    # Fill center column symmetrically (3x6) so open columns (2, 4), (1, 5), (0, 6) mirror cleanly.
    state = from_moves([3, 3, 3, 3, 3, 3])
    res = minimax_search(state, HEURISTICS["center_control"], depth=3, rng=random.Random(7))
    assert set(res.tied_best_columns) == {2, 4}

    # Verify depth=2 search preserves exact ties (10 vs 10) while rejecting near-ties (9)
    # even when alpha-beta pruning activates on MIN branches.
    def custom_eval(s: BoardState, p: Player) -> int:
        # Look at where P1 placed their first piece on bottom row.
        if s.grid[5][2] == int(p):
            return 10
        if s.grid[5][4] == int(p):
            return 10
        if s.grid[5][3] == int(p):
            return 9
        return 0

    res_custom = minimax_search(BoardState.initial(), custom_eval, depth=2)
    assert set(res_custom.tied_best_columns) == {2, 4}
    assert res_custom.score == 10
    assert 3 not in res_custom.tied_best_columns


def test_agent_rejects_invalid_depth_or_terminal_state() -> None:
    with pytest.raises(ValueError):
        ConnectFourAgent(AgentConfig(heuristic_name="window_material", depth=0))

    terminal = from_moves([0, 4, 0, 4, 0, 4, 0])
    agent = ConnectFourAgent(AgentConfig(heuristic_name="window_material", depth=3, seed=1))
    with pytest.raises(ValueError, match="terminal"):
        agent.choose_move(terminal)
