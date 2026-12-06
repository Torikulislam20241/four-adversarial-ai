"""Command-line interface for Connect Four gameplay, benchmarks, and experiments."""

from __future__ import annotations

import argparse
import csv
from collections.abc import Sequence
from pathlib import Path

from connect_four_ai.ai.heuristics import HEURISTICS
from connect_four_ai.domain.rules import from_moves
from connect_four_ai.experiments.records import (
    load_game_records,
    regenerate_ai_vs_ai_summaries,
    regenerate_human_vs_ai_summaries,
)
from connect_four_ai.experiments.runner import run_depth_benchmark, run_round_robin
from connect_four_ai.ui.app import launch_gui


def _print_csv_table(csv_path: Path, title: str) -> None:
    if not csv_path.exists():
        print(f"{title}: (no file at {csv_path})")
        return
    with csv_path.open("r", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        print(f"{title}: (empty)")
        return

    headers = list(rows[0].keys())
    widths = {
        h: max(len(h), *(len(str(r.get(h, ""))) for r in rows))
        for h in headers
    }
    print(f"\n=== {title} ===")
    print(" | ".join(h.ljust(widths[h]) for h in headers))
    print("-+-".join("-" * widths[h] for h in headers))
    for r in rows:
        print(" | ".join(str(r.get(h, "")).ljust(widths[h]) for h in headers))


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level argparse CLI parser."""
    parser = argparse.ArgumentParser(
        prog="connect-four-ai",
        description="Connect Four adversarial search and heuristic evaluation CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. play
    play_cmd = sub.add_parser("play", help="Launch Tkinter GUI for Human-vs-AI gameplay.")
    play_cmd.add_argument("--heuristic", choices=list(HEURISTICS), default=None)
    play_cmd.add_argument("--depth", type=int, default=5)
    play_cmd.add_argument("--starter", choices=["human", "ai"], default="human")
    play_cmd.add_argument("--results-dir", type=Path, default=Path("results/human_vs_ai"))
    play_cmd.add_argument("--screenshots-dir", type=Path, default=Path("screenshots"))
    play_cmd.add_argument(
        "--ai-summary-csv",
        type=Path,
        default=Path("results/ai_vs_ai/summary_overall.csv"),
    )

    # 2. benchmark
    bench_cmd = sub.add_parser("benchmark", help="Measure runtime and node counts across depths.")
    bench_cmd.add_argument("--depths", type=int, nargs="+", default=[3, 4, 5, 6])
    bench_cmd.add_argument("--games", type=int, default=2)
    bench_cmd.add_argument("--seed", type=int, default=101)

    # 3. experiment
    exp_cmd = sub.add_parser("experiment", help="Run balanced AI-vs-AI round-robin experiments.")
    exp_cmd.add_argument("--depth", type=int, default=5)
    exp_cmd.add_argument("--games-per-pairing", type=int, default=100)
    exp_cmd.add_argument("--seed", type=int, default=20260101)
    exp_cmd.add_argument("--opening-random-plies", type=int, default=0)
    exp_cmd.add_argument("--workers", type=int, default=1)
    exp_cmd.add_argument("--experiment-id", type=str, default=None)
    exp_cmd.add_argument("--output-dir", type=Path, default=Path("results/ai_vs_ai"))
    exp_cmd.add_argument("--overwrite", action="store_true")

    # 4. summarize
    sum_cmd = sub.add_parser("summarize", help="Regenerate CSV summaries from raw JSONL records.")
    sum_cmd.add_argument("--mode", choices=["ai_vs_ai", "human_vs_ai"], required=True)
    sum_cmd.add_argument("--jsonl", type=Path, required=True)
    sum_cmd.add_argument("--out-dir", type=Path, default=None)

    # 5. replay
    rep_cmd = sub.add_parser("replay", help="Replay and inspect a recorded game from JSONL.")
    rep_cmd.add_argument("--jsonl", type=Path, required=True)
    rep_cmd.add_argument("--game-id", type=str, required=True)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "play":
        launch_gui(
            heuristic=args.heuristic,
            depth=args.depth,
            starter=args.starter,
            results_dir=args.results_dir,
            screenshots_dir=args.screenshots_dir,
            ai_summary_csv=args.ai_summary_csv,
        )
        return 0

    if args.command == "benchmark":
        rows = run_depth_benchmark(
            depths=tuple(args.depths),
            games_per_depth=args.games,
            master_seed=args.seed,
        )
        headers = list(rows[0].keys())
        widths = {h: max(len(h), *(len(str(r[h])) for r in rows)) for h in headers}
        print("\n=== Depth Benchmark ===")
        print(" | ".join(h.ljust(widths[h]) for h in headers))
        print("-+-".join("-" * widths[h] for h in headers))
        for r in rows:
            print(" | ".join(str(r[h]).ljust(widths[h]) for h in headers))
        return 0

    if args.command == "experiment":
        paths = run_round_robin(
            args.output_dir,
            games_per_pairing=args.games_per_pairing,
            depth=args.depth,
            master_seed=args.seed,
            experiment_id=args.experiment_id,
            opening_random_plies=args.opening_random_plies,
            workers=args.workers,
            overwrite=args.overwrite,
        )
        print(f"Saved raw records: {paths.jsonl_path}")
        print(f"Saved metadata:    {paths.metadata_path}")
        _print_csv_table(paths.overall_csv_path, "Overall Heuristic Standings")
        _print_csv_table(paths.pairwise_csv_path, "Pairwise Matchups")
        return 0

    if args.command == "summarize":
        if args.mode == "ai_vs_ai":
            overall_path, pairwise_path = regenerate_ai_vs_ai_summaries(
                args.jsonl,
                args.out_dir,
            )
            _print_csv_table(overall_path, "Overall Heuristic Standings")
            _print_csv_table(pairwise_path, "Pairwise Matchups")
        else:
            summary_path = regenerate_human_vs_ai_summaries(args.jsonl, args.out_dir)
            _print_csv_table(summary_path, "Human vs AI Summary")
        return 0

    if args.command == "replay":
        records = load_game_records(args.jsonl)
        match = next((r for r in records if r.game_id == args.game_id), None)
        if match is None:
            print(f"Game ID {args.game_id!r} not found in {args.jsonl}")
            return 1
        final_state = from_moves(match.move_sequence)
        print(
            f"Game {match.game_id} ({match.mode}, depth={match.search_depth})\n"
            f"P1 ({match.player1_kind}): {match.player1_heuristic or 'human'}\n"
            f"P2 ({match.player2_kind}): {match.player2_heuristic or 'human'}\n"
            f"Winner: {match.winner} ({match.winner_label}) in {match.move_count} moves\n"
            f"Moves (0-based cols): {match.move_sequence}\n"
        )
        print(final_state.to_ascii())
        return 0

    parser.error(f"Unhandled command: {args.command}")
    return 2
