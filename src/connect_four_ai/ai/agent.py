"""Shared Connect Four AI agent boundary used by GUI and experiment runners."""

from __future__ import annotations

import random
from dataclasses import dataclass

from connect_four_ai.ai.heuristics import (
    HEURISTIC_CONFIG_VERSION,
    HeuristicFn,
    get_heuristic,
)
from connect_four_ai.ai.search import SearchResult, minimax_search
from connect_four_ai.domain.state import BoardState


@dataclass(frozen=True, slots=True)
class AgentConfig:
    """Configuration describing a Connect Four minimax AI agent."""

    heuristic_name: str
    depth: int = 5
    seed: int | None = None
    weights_version: str = HEURISTIC_CONFIG_VERSION


class ConnectFourAgent:
    """Stateless-per-move AI agent wrapping heuristic selection and alpha-beta search."""

    def __init__(self, config: AgentConfig) -> None:
        if config.depth < 1:
            raise ValueError(f"Agent search depth must be >= 1, got {config.depth}")
        self.config = config
        self._heuristic: HeuristicFn = get_heuristic(config.heuristic_name)
        self._default_rng = random.Random(config.seed) if config.seed is not None else None

    @property
    def heuristic_name(self) -> str:
        """Return the configured heuristic identifier."""
        return self.config.heuristic_name

    @property
    def depth(self) -> int:
        """Return the configured minimax ply depth."""
        return self.config.depth

    def choose_move(
        self,
        state: BoardState,
        *,
        rng: random.Random | None = None,
    ) -> SearchResult:
        """Select the best legal move for ``state.current_player``."""
        active_rng = rng if rng is not None else self._default_rng
        return minimax_search(
            state=state,
            heuristic=self._heuristic,
            depth=self.config.depth,
            rng=active_rng,
        )
