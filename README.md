# Connect Four Adversarial AI

A modular Connect Four engine in Python built to benchmark four board-evaluation heuristics under depth-limited minimax with alpha-beta pruning, supporting both automated AI-vs-AI round-robin evaluation and interactive Human-vs-AI play.

## Highlights

- **Pure Domain Layer (`domain/`)**: Immutable 6×7 `BoardState`, gravity validation, win/draw detection across all 69 four-cell windows, and center-first move ordering.
- **Adversarial Search & Heuristics (`ai/`)**:
  - Depth-limited minimax with alpha-beta pruning, distance-aware terminal scoring (`WIN_SCORE - ply`), and exact-tie preservation at the root for reproducible seeded tie-breaking.
  - Four independent evaluation functions under versioned weights (`HEURISTIC_CONFIG_VERSION = "v1.0"`):
    1. `window_material` — baseline uncontested 1/2/3-in-a-row 4-cell window scoring.
    2. `center_control` — positional preference for central columns combined with uncontested window counts.
    3. `playable_threats` — distinguishes immediately playable 3-in-a-row threats from stacked lines and penalizes opponent immediate threats more heavily.
    4. `fork_and_defense` — scores multi-column forcing forks and penalizes tactical traps leaving immediate opponent wins.
- **Reproducible Experiments (`experiments/`)**:
  - Balanced 6-pairing AI-vs-AI round-robin runner (100 games per pairing with 50 first-player starts each, using deterministic SHA-256 derived game seeds).
  - Append-only JSONL raw match records and reproducible CSV summary generators (`summary_overall.csv`, `summary_pairwise.csv`, `summary.csv`).
- **Tkinter GUI & CLI (`ui/`, `cli.py`)**:
  - Interactive desktop board running AI search off the UI thread, supporting auto-alternating starting players, live Human-vs-AI scoreboard tracking, and PNG snapshot export.

## Getting Started

Requires **Python 3.11+**. The core game, CLI, batch experiment runner, and Tkinter GUI use only the Python standard library (`pytest` is optional for tests; `pillow` is optional for desktop PNG snapshots).

```powershell
# Optional editable install (exposes `connect-four-ai` command)
python -m pip install --no-build-isolation --no-deps -e .

# Run the unit and integration test suite
pytest -v

# Launch the interactive Tkinter Human-vs-AI GUI
python -m connect_four_ai play

# Run a search-depth latency and node-count benchmark
python -m connect_four_ai benchmark --depths 3 4 5 --games 4

# Run the balanced 600-game AI-vs-AI round-robin at depth 5
python -m connect_four_ai experiment --depth 5 --games-per-pairing 100 --seed 20260101 --workers 8 --overwrite

# Regenerate CSV summaries from raw JSONL logs
python -m connect_four_ai summarize --mode ai_vs_ai --jsonl results/ai_vs_ai/games.jsonl
python -m connect_four_ai summarize --mode human_vs_ai --jsonl results/human_vs_ai/games.jsonl

# Replay any recorded game as an ASCII board
python -m connect_four_ai replay --jsonl results/ai_vs_ai/games.jsonl --game-id <GAME_ID>
```

## Project Layout

```text
.
├── docs/
│   └── architecture.md
├── pyproject.toml
├── README.md
├── results/
│   ├── ai_vs_ai/
│   └── human_vs_ai/
├── screenshots/
├── src/
│   └── connect_four_ai/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── domain/
│       │   ├── state.py
│       │   └── rules.py
│       ├── ai/
│       │   ├── agent.py
│       │   ├── heuristics.py
│       │   └── search.py
│       ├── experiments/
│       │   ├── records.py
│       │   └── runner.py
│       └── ui/
│           └── app.py
└── tests/
    ├── test_domain.py
    ├── test_experiments.py
    ├── test_heuristics.py
    ├── test_search.py
    └── test_ui_and_cli.py
```

See [docs/architecture.md](docs/architecture.md) for module responsibilities, search design, heuristic specifications, and the experiment protocol.
