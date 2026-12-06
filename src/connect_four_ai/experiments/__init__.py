"""Experiment runner, JSONL game records, and CSV summaries."""

from connect_four_ai.experiments.records import (
    GameRecord,
    append_game_record,
    format_wl_ratio,
    load_game_records,
    regenerate_ai_vs_ai_summaries,
    regenerate_human_vs_ai_summaries,
    summarize_ai_vs_ai,
    summarize_human_vs_ai,
    write_csv_rows,
    write_experiment_metadata,
)
from connect_four_ai.experiments.runner import (
    ExperimentPaths,
    build_round_robin_specs,
    derive_game_seed,
    play_ai_game,
    record_human_vs_ai_game,
    run_depth_benchmark,
    run_round_robin,
)

__all__ = [
    "ExperimentPaths",
    "GameRecord",
    "append_game_record",
    "build_round_robin_specs",
    "derive_game_seed",
    "format_wl_ratio",
    "load_game_records",
    "play_ai_game",
    "record_human_vs_ai_game",
    "regenerate_ai_vs_ai_summaries",
    "regenerate_human_vs_ai_summaries",
    "run_depth_benchmark",
    "run_round_robin",
    "summarize_ai_vs_ai",
    "summarize_human_vs_ai",
    "write_csv_rows",
    "write_experiment_metadata",
]
