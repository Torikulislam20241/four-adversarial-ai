"""Append-only JSONL game records and reproducible CSV summary generators."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True, slots=True)
class GameRecord:
    """Persistent record of one completed Connect Four game."""

    experiment_id: str
    game_id: str
    mode: str
    player1_kind: str
    player2_kind: str
    player1_heuristic: str | None
    player2_heuristic: str | None
    search_depth: int
    heuristic_weights_version: str
    seed: int | None
    starting_side: str
    move_sequence: list[int]
    winner: str
    winner_label: str
    move_count: int
    elapsed_seconds: float
    node_count_by_player: dict[str, int]
    opening_random_plies: int = 0
    timestamp_utc: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Convert the record into a JSON-serializable dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GameRecord:
        """Reconstruct a GameRecord from a parsed JSON dictionary."""
        return cls(
            experiment_id=str(data["experiment_id"]),
            game_id=str(data["game_id"]),
            mode=str(data["mode"]),
            player1_kind=str(data["player1_kind"]),
            player2_kind=str(data["player2_kind"]),
            player1_heuristic=data.get("player1_heuristic"),
            player2_heuristic=data.get("player2_heuristic"),
            search_depth=int(data["search_depth"]),
            heuristic_weights_version=str(data["heuristic_weights_version"]),
            seed=int(data["seed"]) if data.get("seed") is not None else None,
            starting_side=str(data["starting_side"]),
            move_sequence=[int(col) for col in data["move_sequence"]],
            winner=str(data["winner"]),
            winner_label=str(data["winner_label"]),
            move_count=int(data["move_count"]),
            elapsed_seconds=float(data["elapsed_seconds"]),
            node_count_by_player={
                "player1": int(data["node_count_by_player"].get("player1", 0)),
                "player2": int(data["node_count_by_player"].get("player2", 0)),
            },
            opening_random_plies=int(data.get("opening_random_plies", 0)),
            timestamp_utc=str(data.get("timestamp_utc", "")),
        )


def append_game_record(jsonl_path: Path, record: GameRecord) -> None:
    """Append a single GameRecord line to ``jsonl_path`` without altering earlier records."""
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    with jsonl_path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record.to_dict(), ensure_ascii=False) + "\n")


def load_game_records(jsonl_path: Path) -> list[GameRecord]:
    """Load all GameRecord entries from a JSONL file."""
    if not jsonl_path.exists():
        return []
    records: list[GameRecord] = []
    with jsonl_path.open("r", encoding="utf-8") as handle:
        for line_no, raw_line in enumerate(handle, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                payload = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Malformed JSON on line {line_no} of {jsonl_path}: {exc}"
                ) from exc
            records.append(GameRecord.from_dict(payload))
    return records


def write_experiment_metadata(metadata_path: Path, metadata: dict[str, Any]) -> None:
    """Write run configuration and heuristic weights metadata as formatted JSON."""
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def format_wl_ratio(wins: int, losses: int) -> str:
    """Format a win-loss ratio cleanly even when losses equal zero."""
    if losses == 0:
        if wins == 0:
            return "0.0000"
        return "inf"
    return f"{wins / losses:.4f}"


def _wl_sort_key(wins: int, losses: int) -> float:
    if losses == 0:
        return float("inf") if wins > 0 else 0.0
    return wins / losses


def summarize_ai_vs_ai(
    records: Iterable[GameRecord],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Compute overall per-heuristic and pairwise matchup summaries from AI-vs-AI games."""
    overall: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "games": 0,
            "wins": 0,
            "losses": 0,
            "draws": 0,
            "games_as_p1": 0,
            "wins_as_p1": 0,
            "losses_as_p1": 0,
            "draws_as_p1": 0,
            "games_as_p2": 0,
            "wins_as_p2": 0,
            "losses_as_p2": 0,
            "draws_as_p2": 0,
            "total_moves": 0,
            "total_nodes": 0,
            "total_elapsed_seconds": 0.0,
        }
    )

    pairwise: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {
            "games": 0,
            "a_wins": 0,
            "b_wins": 0,
            "draws": 0,
            "a_wins_when_p1": 0,
            "b_wins_when_p2": 0,
            "draws_when_a_p1": 0,
            "a_wins_when_p2": 0,
            "b_wins_when_p1": 0,
            "draws_when_b_p1": 0,
        }
    )

    for rec in records:
        if rec.mode != "ai_vs_ai":
            continue
        h1 = rec.player1_heuristic
        h2 = rec.player2_heuristic
        if h1 is None or h2 is None:
            continue

        s1 = overall[h1]
        s2 = overall[h2]
        s1["games"] += 1
        s2["games"] += 1
        s1["games_as_p1"] += 1
        s2["games_as_p2"] += 1
        s1["total_moves"] += rec.move_count
        s2["total_moves"] += rec.move_count
        s1["total_nodes"] += rec.node_count_by_player.get("player1", 0)
        s2["total_nodes"] += rec.node_count_by_player.get("player2", 0)
        s1["total_elapsed_seconds"] += rec.elapsed_seconds
        s2["total_elapsed_seconds"] += rec.elapsed_seconds

        pair_a, pair_b = sorted((h1, h2))
        pair = pairwise[(pair_a, pair_b)]
        pair["games"] += 1

        if rec.winner == "player1":
            s1["wins"] += 1
            s1["wins_as_p1"] += 1
            s2["losses"] += 1
            s2["losses_as_p2"] += 1
            if h1 == pair_a:
                pair["a_wins"] += 1
                pair["a_wins_when_p1"] += 1
            else:
                pair["b_wins"] += 1
                pair["b_wins_when_p1"] += 1
        elif rec.winner == "player2":
            s2["wins"] += 1
            s2["wins_as_p2"] += 1
            s1["losses"] += 1
            s1["losses_as_p1"] += 1
            if h2 == pair_b:
                pair["b_wins"] += 1
                pair["b_wins_when_p2"] += 1
            else:
                pair["a_wins"] += 1
                pair["a_wins_when_p2"] += 1
        else:
            s1["draws"] += 1
            s1["draws_as_p1"] += 1
            s2["draws"] += 1
            s2["draws_as_p2"] += 1
            pair["draws"] += 1
            if h1 == pair_a:
                pair["draws_when_a_p1"] += 1
            else:
                pair["draws_when_b_p1"] += 1

    overall_rows: list[dict[str, Any]] = []
    for heuristic, stats in overall.items():
        games = stats["games"]
        wins = stats["wins"]
        losses = stats["losses"]
        draws = stats["draws"]
        g1 = stats["games_as_p1"]
        g2 = stats["games_as_p2"]
        overall_rows.append(
            {
                "heuristic": heuristic,
                "games": games,
                "wins": wins,
                "losses": losses,
                "draws": draws,
                "win_rate": round(wins / games, 4) if games else 0.0,
                "loss_rate": round(losses / games, 4) if games else 0.0,
                "draw_rate": round(draws / games, 4) if games else 0.0,
                "points_rate": round((wins + 0.5 * draws) / games, 4) if games else 0.0,
                "wl_ratio": format_wl_ratio(wins, losses),
                "games_as_p1": g1,
                "wins_as_p1": stats["wins_as_p1"],
                "losses_as_p1": stats["losses_as_p1"],
                "draws_as_p1": stats["draws_as_p1"],
                "win_rate_as_p1": round(stats["wins_as_p1"] / g1, 4) if g1 else 0.0,
                "games_as_p2": g2,
                "wins_as_p2": stats["wins_as_p2"],
                "losses_as_p2": stats["losses_as_p2"],
                "draws_as_p2": stats["draws_as_p2"],
                "win_rate_as_p2": round(stats["wins_as_p2"] / g2, 4) if g2 else 0.0,
                "avg_moves": round(stats["total_moves"] / games, 2) if games else 0.0,
                "avg_nodes_per_game": round(stats["total_nodes"] / games, 1) if games else 0.0,
                "avg_elapsed_seconds": round(stats["total_elapsed_seconds"] / games, 4)
                if games
                else 0.0,
            }
        )

    overall_rows.sort(
        key=lambda row: (
            row["points_rate"],
            row["win_rate"],
            _wl_sort_key(row["wins"], row["losses"]),
            row["heuristic"],
        ),
        reverse=True,
    )

    pairwise_rows: list[dict[str, Any]] = []
    for (pair_a, pair_b), p in sorted(pairwise.items()):
        games = p["games"]
        pairwise_rows.append(
            {
                "heuristic_a": pair_a,
                "heuristic_b": pair_b,
                "games": games,
                "a_wins": p["a_wins"],
                "b_wins": p["b_wins"],
                "draws": p["draws"],
                "a_win_rate": round(p["a_wins"] / games, 4) if games else 0.0,
                "b_win_rate": round(p["b_wins"] / games, 4) if games else 0.0,
                "a_wl_ratio": format_wl_ratio(p["a_wins"], p["b_wins"]),
                "b_wl_ratio": format_wl_ratio(p["b_wins"], p["a_wins"]),
                "a_wins_when_p1": p["a_wins_when_p1"],
                "b_wins_when_p2": p["b_wins_when_p2"],
                "draws_when_a_p1": p["draws_when_a_p1"],
                "a_wins_when_p2": p["a_wins_when_p2"],
                "b_wins_when_p1": p["b_wins_when_p1"],
                "draws_when_b_p1": p["draws_when_b_p1"],
            }
        )

    return overall_rows, pairwise_rows


def summarize_human_vs_ai(records: Iterable[GameRecord]) -> list[dict[str, Any]]:
    """Aggregate human-vs-AI results per heuristic and by starting side."""
    per_heuristic: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "games": 0,
            "ai_wins": 0,
            "human_wins": 0,
            "draws": 0,
            "ai_first_games": 0,
            "ai_first_ai_wins": 0,
            "ai_first_human_wins": 0,
            "ai_first_draws": 0,
            "human_first_games": 0,
            "human_first_ai_wins": 0,
            "human_first_human_wins": 0,
            "human_first_draws": 0,
            "total_moves": 0,
            "total_ai_nodes": 0,
            "total_elapsed_seconds": 0.0,
        }
    )

    for rec in records:
        if rec.mode != "human_vs_ai":
            continue
        if rec.player1_kind == "human" and rec.player2_kind == "ai":
            heuristic = rec.player2_heuristic or "unknown"
            ai_slot = "player2"
            human_slot = "player1"
            human_started = True
        elif rec.player1_kind == "ai" and rec.player2_kind == "human":
            heuristic = rec.player1_heuristic or "unknown"
            ai_slot = "player1"
            human_slot = "player2"
            human_started = False
        else:
            continue

        s = per_heuristic[heuristic]
        s["games"] += 1
        s["total_moves"] += rec.move_count
        s["total_ai_nodes"] += rec.node_count_by_player.get(ai_slot, 0)
        s["total_elapsed_seconds"] += rec.elapsed_seconds

        if human_started:
            s["human_first_games"] += 1
        else:
            s["ai_first_games"] += 1

        if rec.winner == ai_slot:
            s["ai_wins"] += 1
            if human_started:
                s["human_first_ai_wins"] += 1
            else:
                s["ai_first_ai_wins"] += 1
        elif rec.winner == human_slot:
            s["human_wins"] += 1
            if human_started:
                s["human_first_human_wins"] += 1
            else:
                s["ai_first_human_wins"] += 1
        else:
            s["draws"] += 1
            if human_started:
                s["human_first_draws"] += 1
            else:
                s["ai_first_draws"] += 1

    rows: list[dict[str, Any]] = []
    for heuristic, s in sorted(per_heuristic.items()):
        games = s["games"]
        rows.append(
            {
                "heuristic": heuristic,
                "games": games,
                "ai_wins": s["ai_wins"],
                "human_wins": s["human_wins"],
                "draws": s["draws"],
                "ai_win_rate": round(s["ai_wins"] / games, 4) if games else 0.0,
                "human_win_rate": round(s["human_wins"] / games, 4) if games else 0.0,
                "draw_rate": round(s["draws"] / games, 4) if games else 0.0,
                "ai_wl_ratio": format_wl_ratio(s["ai_wins"], s["human_wins"]),
                "human_wl_ratio": format_wl_ratio(s["human_wins"], s["ai_wins"]),
                "ai_first_games": s["ai_first_games"],
                "ai_first_ai_wins": s["ai_first_ai_wins"],
                "ai_first_human_wins": s["ai_first_human_wins"],
                "ai_first_draws": s["ai_first_draws"],
                "human_first_games": s["human_first_games"],
                "human_first_ai_wins": s["human_first_ai_wins"],
                "human_first_human_wins": s["human_first_human_wins"],
                "human_first_draws": s["human_first_draws"],
                "avg_moves": round(s["total_moves"] / games, 2) if games else 0.0,
                "avg_ai_nodes_per_game": round(s["total_ai_nodes"] / games, 1)
                if games
                else 0.0,
                "avg_elapsed_seconds": round(s["total_elapsed_seconds"] / games, 4)
                if games
                else 0.0,
            }
        )
    return rows


def write_csv_rows(
    csv_path: Path,
    rows: list[dict[str, Any]],
    fieldnames: list[str] | None = None,
) -> None:
    """Write summary dictionaries to CSV with deterministic headers."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    if not rows and not fieldnames:
        csv_path.write_text("", encoding="utf-8")
        return
    headers = fieldnames if fieldnames is not None else list(rows[0].keys())
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def regenerate_ai_vs_ai_summaries(
    jsonl_path: Path,
    out_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Rebuild AI-vs-AI overall and pairwise CSV summaries from raw JSONL records."""
    target_dir = out_dir or jsonl_path.parent
    records = load_game_records(jsonl_path)
    overall_rows, pairwise_rows = summarize_ai_vs_ai(records)

    overall_path = target_dir / "summary_overall.csv"
    pairwise_path = target_dir / "summary_pairwise.csv"
    write_csv_rows(overall_path, overall_rows)
    write_csv_rows(pairwise_path, pairwise_rows)
    return overall_path, pairwise_path


def regenerate_human_vs_ai_summaries(
    jsonl_path: Path,
    out_dir: Path | None = None,
) -> Path:
    """Rebuild Human-vs-AI summary CSV from raw JSONL records."""
    target_dir = out_dir or jsonl_path.parent
    records = load_game_records(jsonl_path)
    rows = summarize_human_vs_ai(records)
    summary_path = target_dir / "summary.csv"
    write_csv_rows(summary_path, rows)
    return summary_path
