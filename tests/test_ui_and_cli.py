"""Tests for the CLI commands and Tkinter UI controller logic."""

import json
import time
import tkinter as tk
from pathlib import Path

from connect_four_ai.cli import main
from connect_four_ai.domain import from_moves
from connect_four_ai.ui.app import ConnectFourApp, render_board_png


def test_cli_experiment_summarize_and_replay(tmp_path: Path, capsys) -> None:
    out_dir = tmp_path / "exp"
    code = main(
        [
            "experiment",
            "--depth",
            "2",
            "--games-per-pairing",
            "2",
            "--seed",
            "99",
            "--output-dir",
            str(out_dir),
        ]
    )
    assert code == 0
    captured = capsys.readouterr().out
    assert "Overall Heuristic Standings" in captured
    assert "Pairwise Matchups" in captured
    assert (out_dir / "games.jsonl").exists()
    assert (out_dir / "summary_overall.csv").exists()
    assert (out_dir / "summary_pairwise.csv").exists()

    assert (
        main(["summarize", "--mode", "ai_vs_ai", "--jsonl", str(out_dir / "games.jsonl")])
        == 0
    )

    first_line = (out_dir / "games.jsonl").read_text(encoding="utf-8").splitlines()[0]
    game_id = json.loads(first_line)["game_id"]
    assert main(["replay", "--jsonl", str(out_dir / "games.jsonl"), "--game-id", game_id]) == 0


def test_tk_ui_smoke_and_board_png_export(tmp_path: Path) -> None:
    root = tk.Tk()
    root.withdraw()
    try:
        app = ConnectFourApp(
            root,
            initial_heuristic="window_material",
            initial_depth=2,
            initial_starter="human",
            results_dir=tmp_path / "human",
            screenshots_dir=tmp_path / "shots",
            ai_summary_csv=tmp_path / "missing.csv",
        )
        assert app.handle_human_move(3) is True
        assert app.handle_human_move(3) is False
        for _ in range(50):
            root.update()
            if not app._ai_thinking:
                break
            time.sleep(0.02)
        assert not app._ai_thinking
        assert app._state.move_count == 2
    finally:
        root.destroy()

    png_path = render_board_png(
        from_moves([3, 2, 3, 2, 3, 2, 3]),
        tmp_path / "shots" / "sample.png",
        title="Test Board",
    )
    assert png_path.exists()
    assert png_path.stat().st_size > 1000
