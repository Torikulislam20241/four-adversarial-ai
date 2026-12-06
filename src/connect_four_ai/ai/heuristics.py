"""Board evaluation heuristics and shared configuration for Connect Four AI."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass

from connect_four_ai.domain.rules import ALL_WINDOWS, playable_cells_by_column
from connect_four_ai.domain.state import COLS, EMPTY, ROWS, BoardState, Player

HEURISTIC_CONFIG_VERSION: str = "v1.0"

HeuristicFn = Callable[[BoardState, Player], int]


@dataclass(frozen=True, slots=True)
class HeuristicConfig:
    """Named weights shared and logged across experiments for reproducibility."""

    version: str = HEURISTIC_CONFIG_VERSION
    column_weights: tuple[int, ...] = (1, 3, 6, 12, 6, 3, 1)

    # 1. Window material (baseline)
    wm_three: int = 50
    wm_two: int = 10
    wm_one: int = 1
    wm_opp_three: int = 50
    wm_opp_two: int = 10
    wm_opp_one: int = 1

    # 2. Center control (positional emphasis + minor window terms)
    cc_center_multiplier: int = 4
    cc_three: int = 25
    cc_two: int = 5
    cc_one: int = 1
    cc_opp_three: int = 25
    cc_opp_two: int = 5
    cc_opp_one: int = 1

    # 3. Playable threats (distinguishes immediate playable threats from stacked ones)
    pt_playable_three: int = 250
    pt_stacked_three: int = 60
    pt_opp_playable_three: int = 340
    pt_opp_stacked_three: int = 75
    pt_two_base: int = 12
    pt_two_per_playable_empty: int = 10
    pt_opp_two_base: int = 14
    pt_opp_two_per_playable_empty: int = 12
    pt_center_tiebreak: int = 2

    # 4. Fork and defense (forcing multi-column threats & trap avoidance)
    fd_fork_bonus: int = 3000
    fd_immediate_win: int = 400
    fd_opp_fork_penalty: int = 4000
    fd_opp_immediate_win_penalty: int = 800
    fd_stacked_three: int = 85
    fd_opp_stacked_three: int = 95
    fd_two_base: int = 15
    fd_two_per_playable_empty: int = 12
    fd_opp_two_base: int = 18
    fd_opp_two_per_playable_empty: int = 14
    fd_center_multiplier: int = 2

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation of all heuristic weights."""
        data = asdict(self)
        data["column_weights"] = list(self.column_weights)
        return data


DEFAULT_HEURISTIC_CONFIG = HeuristicConfig()


def _count_window(
    grid: tuple[tuple[int, ...], ...],
    window: tuple[tuple[int, int], ...],
    player_val: int,
    opp_val: int,
) -> tuple[int, int]:
    """Return ``(player_count, opp_count)`` inside a 4-cell window."""
    p_count = 0
    o_count = 0
    for r, c in window:
        cell = grid[r][c]
        if cell == player_val:
            p_count += 1
        elif cell == opp_val:
            o_count += 1
    return p_count, o_count


def evaluate_window_material(
    state: BoardState,
    player: Player,
    config: HeuristicConfig = DEFAULT_HEURISTIC_CONFIG,
) -> int:
    """Heuristic 1: uncontested 4-cell window material baseline."""
    grid = state.grid
    p_val = int(player)
    o_val = int(player.opponent)
    score = 0

    for window in ALL_WINDOWS:
        p_count, o_count = _count_window(grid, window, p_val, o_val)
        if o_count == 0 and p_count > 0:
            if p_count == 3:
                score += config.wm_three
            elif p_count == 2:
                score += config.wm_two
            elif p_count == 1:
                score += config.wm_one
        elif p_count == 0 and o_count > 0:
            if o_count == 3:
                score -= config.wm_opp_three
            elif o_count == 2:
                score -= config.wm_opp_two
            elif o_count == 1:
                score -= config.wm_opp_one

    return score


def evaluate_center_control(
    state: BoardState,
    player: Player,
    config: HeuristicConfig = DEFAULT_HEURISTIC_CONFIG,
) -> int:
    """Heuristic 2: emphasize central column occupancy plus uncontested windows."""
    grid = state.grid
    p_val = int(player)
    o_val = int(player.opponent)
    col_weights = config.column_weights
    score = 0

    for r in range(ROWS):
        row = grid[r]
        for c in range(COLS):
            cell = row[c]
            if cell == p_val:
                score += col_weights[c] * config.cc_center_multiplier
            elif cell == o_val:
                score -= col_weights[c] * config.cc_center_multiplier

    for window in ALL_WINDOWS:
        p_count, o_count = _count_window(grid, window, p_val, o_val)
        if o_count == 0 and p_count > 0:
            if p_count == 3:
                score += config.cc_three
            elif p_count == 2:
                score += config.cc_two
            elif p_count == 1:
                score += config.cc_one
        elif p_count == 0 and o_count > 0:
            if o_count == 3:
                score -= config.cc_opp_three
            elif o_count == 2:
                score -= config.cc_opp_two
            elif o_count == 1:
                score -= config.cc_opp_one

    return score


def evaluate_playable_threats(
    state: BoardState,
    player: Player,
    config: HeuristicConfig = DEFAULT_HEURISTIC_CONFIG,
) -> int:
    """Heuristic 3: reward immediately playable threats over stacked/blocked lines."""
    grid = state.grid
    p_val = int(player)
    o_val = int(player.opponent)
    landing = playable_cells_by_column(state)
    col_weights = config.column_weights
    score = 0

    for r in range(ROWS):
        row = grid[r]
        for c in range(COLS):
            cell = row[c]
            if cell == p_val:
                score += col_weights[c] * config.pt_center_tiebreak
            elif cell == o_val:
                score -= col_weights[c] * config.pt_center_tiebreak

    for window in ALL_WINDOWS:
        p_count = 0
        o_count = 0
        playable_empties = 0
        single_empty_playable = False

        for r, c in window:
            cell = grid[r][c]
            if cell == p_val:
                p_count += 1
            elif cell == o_val:
                o_count += 1
            else:
                if landing[c] == r:
                    playable_empties += 1
                    single_empty_playable = True

        if o_count == 0:
            if p_count == 3:
                score += (
                    config.pt_playable_three
                    if single_empty_playable
                    else config.pt_stacked_three
                )
            elif p_count == 2:
                score += config.pt_two_base + (
                    config.pt_two_per_playable_empty * playable_empties
                )
        elif p_count == 0:
            if o_count == 3:
                score -= (
                    config.pt_opp_playable_three
                    if single_empty_playable
                    else config.pt_opp_stacked_three
                )
            elif o_count == 2:
                score -= config.pt_opp_two_base + (
                    config.pt_opp_two_per_playable_empty * playable_empties
                )

    return score


def evaluate_fork_and_defense(
    state: BoardState,
    player: Player,
    config: HeuristicConfig = DEFAULT_HEURISTIC_CONFIG,
) -> int:
    """Heuristic 4: reward multi-column forcing forks and penalize tactical traps."""
    grid = state.grid
    p_val = int(player)
    o_val = int(player.opponent)
    landing = playable_cells_by_column(state)
    col_weights = config.column_weights

    score = 0
    for r in range(ROWS):
        row = grid[r]
        for c in range(COLS):
            cell = row[c]
            if cell == p_val:
                score += col_weights[c] * config.fd_center_multiplier
            elif cell == o_val:
                score -= col_weights[c] * config.fd_center_multiplier

    player_win_cols: set[int] = set()
    opp_win_cols: set[int] = set()

    for window in ALL_WINDOWS:
        p_count = 0
        o_count = 0
        playable_empties = 0
        winning_col: int | None = None

        for r, c in window:
            cell = grid[r][c]
            if cell == p_val:
                p_count += 1
            elif cell == o_val:
                o_count += 1
            else:
                if landing[c] == r:
                    playable_empties += 1
                    winning_col = c

        if o_count == 0:
            if p_count == 3:
                if winning_col is not None:
                    player_win_cols.add(winning_col)
                else:
                    score += config.fd_stacked_three
            elif p_count == 2:
                score += config.fd_two_base + (
                    config.fd_two_per_playable_empty * playable_empties
                )
        elif p_count == 0:
            if o_count == 3:
                if winning_col is not None:
                    opp_win_cols.add(winning_col)
                else:
                    score -= config.fd_opp_stacked_three
            elif o_count == 2:
                score -= config.fd_opp_two_base + (
                    config.fd_opp_two_per_playable_empty * playable_empties
                )

    p_wins = len(player_win_cols)
    o_wins = len(opp_win_cols)

    if p_wins > 0:
        score += p_wins * config.fd_immediate_win
        if p_wins >= 2 and o_wins == 0:
            # Opponent cannot block two distinct immediate winning columns on one turn.
            score += config.fd_fork_bonus
        elif p_wins >= 2:
            score += config.fd_fork_bonus // 2

    if o_wins > 0:
        score -= o_wins * config.fd_opp_immediate_win_penalty
        if o_wins >= 2:
            score -= config.fd_opp_fork_penalty

    return score


HEURISTICS: dict[str, HeuristicFn] = {
    "window_material": evaluate_window_material,
    "center_control": evaluate_center_control,
    "playable_threats": evaluate_playable_threats,
    "fork_and_defense": evaluate_fork_and_defense,
}

HEURISTIC_DESCRIPTIONS: dict[str, str] = {
    "window_material": "Baseline evaluator counting uncontested 1/2/3-in-a-row 4-cell windows.",
    "center_control": "Positional evaluator emphasizing central column occupation plus window material.",
    "playable_threats": "Tactical evaluator distinguishing immediately playable 3-in-a-row threats from stacked lines.",
    "fork_and_defense": "Look-ahead forcing evaluator rewarding multi-column winning forks and penalizing opponent traps.",
}


def get_heuristic(name: str) -> HeuristicFn:
    """Look up a registered heuristic evaluator by name."""
    try:
        return HEURISTICS[name]
    except KeyError as exc:
        valid = ", ".join(HEURISTICS)
        raise ValueError(f"Unknown heuristic {name!r}. Valid options: {valid}") from exc
