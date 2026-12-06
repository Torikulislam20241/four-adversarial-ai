"""Depth-limited minimax search with alpha-beta pruning and tie preservation."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass

from connect_four_ai.ai.heuristics import HeuristicFn
from connect_four_ai.domain.rules import (
    CENTER_FIRST_ORDER,
    check_win_from_cell,
    evaluate_outcome,
)
from connect_four_ai.domain.state import (
    COLS,
    EMPTY,
    ROWS,
    BoardState,
    GameStatus,
    Player,
)

WIN_SCORE: int = 1_000_000
_INF: int = 10_000_000


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Result returned by a minimax alpha-beta move selection call."""

    column: int
    score: int
    nodes_visited: int
    elapsed_ms: float
    depth: int
    tied_best_columns: tuple[int, ...]


def minimax_search(
    state: BoardState,
    heuristic: HeuristicFn,
    depth: int = 5,
    *,
    rng: random.Random | None = None,
    move_order: tuple[int, ...] = CENTER_FIRST_ORDER,
) -> SearchResult:
    """Choose the best legal column using depth-limited minimax with alpha-beta pruning.

    Root moves are evaluated with ``alpha = best_score - 1`` so exact integer ties among
    best moves are never masked by fail-hard alpha cutoffs before seeded tie-breaking.
    """
    if depth < 1:
        raise ValueError(f"Search depth must be >= 1, got {depth}")

    initial_outcome = evaluate_outcome(state)
    if initial_outcome.is_terminal:
        raise ValueError("Cannot search for a move on a terminal board state")

    start_ns = time.perf_counter_ns()
    maximizing_player = state.current_player
    minimizing_player = maximizing_player.opponent
    max_val = int(maximizing_player)
    min_val = int(minimizing_player)

    # Local mutable copy for fast branch exploration; caller's BoardState is immutable.
    grid: list[list[int]] = [list(row) for row in state.grid]
    landing_rows: list[int] = [-1] * COLS
    for c in range(COLS):
        for r in range(ROWS - 1, -1, -1):
            if grid[r][c] == EMPTY:
                landing_rows[c] = r
                break

    move_count = state.move_count
    nodes_visited = 1  # Root node

    def alphabeta(
        remaining_depth: int,
        ply: int,
        alpha: int,
        beta: int,
        is_maximizing: bool,
        current_moves: int,
    ) -> int:
        nonlocal nodes_visited
        nodes_visited += 1

        if remaining_depth == 0:
            leaf_state = BoardState(
                grid=tuple(tuple(row) for row in grid),
                current_player=maximizing_player if is_maximizing else minimizing_player,
                move_history=(),
                last_move=None,
            )
            return int(heuristic(leaf_state, maximizing_player))

        if current_moves >= ROWS * COLS:
            return 0

        if is_maximizing:
            best = -_INF
            for col in move_order:
                row = landing_rows[col]
                if row < 0:
                    continue

                grid[row][col] = max_val
                landing_rows[col] = row - 1

                if check_win_from_cell(grid, row, col) is not None:
                    nodes_visited += 1
                    score = WIN_SCORE - (ply + 1)
                elif current_moves + 1 >= ROWS * COLS:
                    nodes_visited += 1
                    score = 0
                else:
                    score = alphabeta(
                        remaining_depth - 1,
                        ply + 1,
                        alpha,
                        beta,
                        False,
                        current_moves + 1,
                    )

                landing_rows[col] = row
                grid[row][col] = EMPTY

                if score > best:
                    best = score
                if best > alpha:
                    alpha = best
                if alpha >= beta:
                    break
            return best
        else:
            best = _INF
            for col in move_order:
                row = landing_rows[col]
                if row < 0:
                    continue

                grid[row][col] = min_val
                landing_rows[col] = row - 1

                if check_win_from_cell(grid, row, col) is not None:
                    nodes_visited += 1
                    score = -WIN_SCORE + (ply + 1)
                elif current_moves + 1 >= ROWS * COLS:
                    nodes_visited += 1
                    score = 0
                else:
                    score = alphabeta(
                        remaining_depth - 1,
                        ply + 1,
                        alpha,
                        beta,
                        True,
                        current_moves + 1,
                    )

                landing_rows[col] = row
                grid[row][col] = EMPTY

                if score < best:
                    best = score
                if best < beta:
                    beta = best
                if alpha >= beta:
                    break
            return best

    best_score = -_INF
    best_columns: list[int] = []

    for col in move_order:
        row = landing_rows[col]
        if row < 0:
            continue

        grid[row][col] = max_val
        landing_rows[col] = row - 1

        if check_win_from_cell(grid, row, col) is not None:
            nodes_visited += 1
            score = WIN_SCORE - 1
        elif move_count + 1 >= ROWS * COLS:
            nodes_visited += 1
            score = 0
        else:
            # Keep search_alpha = best_score - 1 so exact integer ties are preserved.
            search_alpha = -_INF if best_score == -_INF else best_score - 1
            score = alphabeta(
                depth - 1,
                1,
                search_alpha,
                _INF,
                False,
                move_count + 1,
            )

        landing_rows[col] = row
        grid[row][col] = EMPTY

        if score > best_score:
            best_score = score
            best_columns = [col]
        elif score == best_score:
            best_columns.append(col)

    chosen_col = best_columns[0] if rng is None or len(best_columns) == 1 else rng.choice(best_columns)
    elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000.0

    return SearchResult(
        column=chosen_col,
        score=best_score,
        nodes_visited=nodes_visited,
        elapsed_ms=elapsed_ms,
        depth=depth,
        tied_best_columns=tuple(best_columns),
    )


def evaluate_terminal_score(state: BoardState, maximizing_player: Player, ply: int) -> int | None:
    """Compute exact terminal minimax score from ``maximizing_player``'s perspective."""
    outcome = evaluate_outcome(state)
    if outcome.status is GameStatus.ONGOING:
        return None
    if outcome.status is GameStatus.DRAW:
        return 0
    if outcome.winner is maximizing_player:
        return WIN_SCORE - ply
    return -WIN_SCORE + ply
