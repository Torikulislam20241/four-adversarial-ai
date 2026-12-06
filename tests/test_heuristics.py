"""Unit tests for the four Connect Four evaluation heuristics."""

import pytest

from connect_four_ai.ai import (
    HEURISTICS,
    evaluate_center_control,
    evaluate_fork_and_defense,
    evaluate_playable_threats,
    evaluate_window_material,
)
from connect_four_ai.domain import BoardState, Player, apply_move, from_moves


@pytest.mark.parametrize("heuristic_name", list(HEURISTICS))
def test_empty_board_scores_zero(heuristic_name: str) -> None:
    fn = HEURISTICS[heuristic_name]
    empty = BoardState.initial()
    assert fn(empty, Player.PLAYER_1) == 0
    assert fn(empty, Player.PLAYER_2) == 0


@pytest.mark.parametrize("heuristic_name", ["window_material", "center_control"])
def test_symmetric_heuristics_are_antisymmetric(heuristic_name: str) -> None:
    fn = HEURISTICS[heuristic_name]
    state = from_moves([3, 2, 3, 4, 1, 5])
    assert fn(state, Player.PLAYER_1) == -fn(state, Player.PLAYER_2)


def test_defensive_heuristics_penalize_opponent_threats_more_heavily() -> None:
    p1, p2 = int(Player.PLAYER_1), int(Player.PLAYER_2)
    # Symmetric piece placements except swapped colors; defensive heuristics weight opponent threats heavier.
    state = BoardState(
        grid=(
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, p1, 0, 0, 0),
            (0, p1, p2, p1, p2, p2, 0),
        )
    )
    assert evaluate_playable_threats(state, Player.PLAYER_1) + evaluate_playable_threats(
        state, Player.PLAYER_2
    ) <= 0
    assert evaluate_fork_and_defense(state, Player.PLAYER_1) + evaluate_fork_and_defense(
        state, Player.PLAYER_2
    ) <= 0


@pytest.mark.parametrize("heuristic_name", list(HEURISTICS))
def test_horizontal_mirror_symmetry(heuristic_name: str) -> None:
    fn = HEURISTICS[heuristic_name]
    moves_left = [2, 1, 2, 0]
    moves_right = [6 - c for c in moves_left]
    s_left = from_moves(moves_left)
    s_right = from_moves(moves_right)
    assert fn(s_left, Player.PLAYER_1) == fn(s_right, Player.PLAYER_1)


def test_center_control_prefers_center_over_edge() -> None:
    center = apply_move(BoardState.initial(), 3)
    edge = apply_move(BoardState.initial(), 0)
    assert evaluate_center_control(center, Player.PLAYER_1) > evaluate_center_control(
        edge, Player.PLAYER_1
    )


def test_playable_threats_values_immediate_above_stacked() -> None:
    p1, p2 = int(Player.PLAYER_1), int(Player.PLAYER_2)
    s_playable = BoardState(
        grid=(
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, p2),
            (p1, p1, p1, 0, 0, p2, p2),
        )
    )
    s_unplayable = BoardState(
        grid=(
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (p1, p1, p1, 0, 0, 0, p2),
            (p2, 0, p2, 0, 0, p2, 0),
        )
    )
    assert evaluate_playable_threats(s_playable, Player.PLAYER_1) > evaluate_playable_threats(
        s_unplayable, Player.PLAYER_1
    )
    assert evaluate_window_material(s_playable, Player.PLAYER_1) != 0


def test_fork_and_defense_rewards_double_threat_and_penalizes_opp_win() -> None:
    p1, p2 = int(Player.PLAYER_1), int(Player.PLAYER_2)
    # P1 has bottom row open-ended three: (5,2), (5,3), (5,4) -> winning cols 1 AND 5!
    fork_state = BoardState(
        grid=(
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, p2, 0, p2, 0, 0),
            (0, 0, p1, p1, p1, 0, 0),
        )
    )
    # Single immediate win only: (5,1) blocked by p2, only (5,5) is open
    single_threat_state = BoardState(
        grid=(
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0),
            (0, 0, p2, 0, 0, 0, 0),
            (0, p2, p1, p1, p1, 0, 0),
        )
    )
    assert evaluate_fork_and_defense(fork_state, Player.PLAYER_1) > (
        evaluate_fork_and_defense(single_threat_state, Player.PLAYER_1) + 2000
    )

    # Opponent immediate win should be heavily penalized
    assert evaluate_fork_and_defense(fork_state, Player.PLAYER_2) < -3000
