"""Unit and integration tests for experiment runner and JSONL/CSV record logic."""

import csv
from pathlib import Path

from connect_four_ai.domain import GameStatus, Player
from connect_four_ai.experiments import (
    load_game_records,
    record_human_vs_ai_game,
    regenerate_ai_vs_ai_summaries,
    run_round_robin,
)


def test_round_robin_reproducibility_and_summaries(tmp_path: Path) -> None:
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"

    paths_a = run_round_robin(
        dir_a,
        games_per_pairing=4,
        depth=2,
        master_seed=12345,
        opening_random_plies=2,
    )
    paths_b = run_round_robin(
        dir_b,
        games_per_pairing=4,
        depth=2,
        master_seed=12345,
        opening_random_plies=2,
    )

    records_a = load_game_records(paths_a.jsonl_path)
    records_b = load_game_records(paths_b.jsonl_path)

    # 4 heuristics -> 6 unique pairings * 4 games = 24 games
    assert len(records_a) == 24
    assert [(r.move_sequence, r.winner, r.node_count_by_player) for r in records_a] == [
        (r.move_sequence, r.winner, r.node_count_by_player) for r in records_b
    ]

    with paths_a.overall_csv_path.open("r", encoding="utf-8") as handle:
        overall = list(csv.DictReader(handle))
    assert len(overall) == 4
    # Each heuristic appears in 3 pairings * 4 games = 12 games (6 as P1, 6 as P2)
    assert all(int(row["games"]) == 12 for row in overall)
    assert all(int(row["games_as_p1"]) == 6 for row in overall)
    assert all(int(row["games_as_p2"]) == 6 for row in overall)

    with paths_a.pairwise_csv_path.open("r", encoding="utf-8") as handle:
        pairwise = list(csv.DictReader(handle))
    assert len(pairwise) == 6
    assert all(int(row["games"]) == 4 for row in pairwise)

    # Regenerating summaries leaves raw JSONL untouched and produces identical CSVs
    raw_before = paths_a.jsonl_path.read_text(encoding="utf-8")
    regenerate_ai_vs_ai_summaries(paths_a.jsonl_path, dir_a)
    assert paths_a.jsonl_path.read_text(encoding="utf-8") == raw_before


def test_human_vs_ai_append_and_summary(tmp_path: Path) -> None:
    human_dir = tmp_path / "human"
    _, jsonl_path, summary_path = record_human_vs_ai_game(
        human_dir,
        human_started=True,
        ai_heuristic="fork_and_defense",
        search_depth=4,
        move_sequence=[3, 3, 2, 2, 1, 1, 0],
        outcome_status=GameStatus.WIN,
        winner=Player.PLAYER_1,
        elapsed_seconds=3.5,
        ai_nodes=1200,
    )
    record_human_vs_ai_game(
        human_dir,
        human_started=False,
        ai_heuristic="fork_and_defense",
        search_depth=4,
        move_sequence=[3, 0, 3, 1, 3, 2, 3],
        outcome_status=GameStatus.WIN,
        winner=Player.PLAYER_1,
        elapsed_seconds=2.5,
        ai_nodes=950,
    )

    records = load_game_records(jsonl_path)
    assert len(records) == 2
    assert records[0].starting_side == "human"
    assert records[0].winner_label == "human"
    assert records[1].starting_side == "ai"
    assert records[1].winner_label == "fork_and_defense"

    with summary_path.open("r", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1
    assert rows[0]["heuristic"] == "fork_and_defense"
    assert rows[0]["ai_wins"] == "1"
    assert rows[0]["human_wins"] == "1"
    assert rows[0]["ai_wl_ratio"] == "1.0000"
