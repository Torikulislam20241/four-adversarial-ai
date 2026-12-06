# System Architecture

This document describes the design, module boundaries, adversarial search engine, heuristic evaluators, and experiment protocol for the **Connect Four Adversarial AI** project.

## 1. Design Overview

| Decision | Choice | Rationale |
|---|---|---|
| Game | Connect Four (6 rows × 7 columns) | Deterministic, perfect-information, two-player zero-sum game with a rich tactical game tree and 69 four-cell winning windows. |
| Language & Runtime | Python 3.11+ (stdlib core) | Keeps game rules, search, experiment logging, and GUI self-contained without mandatory third-party runtime dependencies. |
| Human Interface | Tkinter | Standard-library GUI featuring hover previews, keyboard shortcuts (`1`–`7`), off-thread search, and live score tracking. |
| Batch Interface | Python `argparse` CLI | Enables repeatable AI-vs-AI round-robin runs, depth benchmarking, CSV summary regeneration, and ASCII game replay. |
| Search Algorithm | Depth-limited minimax with alpha-beta pruning | Evaluates multi-ply responses efficiently while keeping depth, move ordering, and tie-breaking uniform across heuristics. |
| Default Depth | 5 plies (configurable) | Benchmarks at ~35 ms per move for responsive interactive play while exposing multi-ply tactical threats. |
| Persistence | Append-only JSONL + derived CSV | JSONL preserves immutable per-game move sequences and metadata; CSV files aggregate standings deterministically. |

## 2. Game Model and Search Tree

Each state node in the game tree consists of an immutable 6×7 board grid (`row 0` at the top, `row 5` at the bottom) and the active player (`Player.PLAYER_1` or `Player.PLAYER_2`). Legal outgoing edges correspond to non-full columns `0..6`, with pieces dropping to the lowest empty row in the selected column.

Terminal positions (four connected pieces horizontally, vertically, or diagonally, or a full 42-piece draw) bypass heuristic scoring:

- **Win for maximizing player**: `WIN_SCORE - ply` (prefers shorter winning lines)
- **Loss for maximizing player**: `-WIN_SCORE + ply` (delays unavoidable losses)
- **Draw**: `0`

```mermaid
flowchart TD
    Human[Human Player] --> UI[Tkinter Desktop UI]
    CLI[Argparse CLI] --> Runner[Experiment Runner]
    UI --> Agent[ConnectFourAgent]
    Runner --> Agent
    Agent --> Search[Minimax + Alpha-Beta]
    Search --> Eval[Selected Heuristic]
    Search --> Rules[Connect Four Domain Rules]
    Eval --> Rules
    Runner --> Records[Append-Only JSONL Records]
    UI --> Records
    Records --> Summary[Aggregated CSV Summaries]
```

To prevent fail-hard alpha cutoffs from hiding genuine ties among optimal root moves, root children are evaluated with `alpha = best_score - 1`. Seeded random tie-breaking is applied strictly among equally valued best columns.

## 3. Heuristic Evaluators

All four evaluators score nonterminal board states using integer weights centralized in `HeuristicConfig` (`HEURISTIC_CONFIG_VERSION = "v1.0"`):

1. **`window_material`**: Baseline evaluator scanning all 69 four-cell windows and rewarding uncontested 1-, 2-, and 3-in-a-row alignments symmetrically.
2. **`center_control`**: Positional evaluator prioritizing central column occupancy via symmetric column weights `(1, 3, 6, 12, 6, 3, 1)` paired with uncontested window scoring.
3. **`playable_threats`**: Tactical evaluator distinguishing immediately playable 3-in-a-row threats (whose empty square matches the column's next landing row) from stacked threats, while penalizing opponent immediate threats more heavily.
4. **`fork_and_defense`**: Look-ahead forcing evaluator that counts distinct immediate winning columns to reward double-threat forks (`>= 2` winning columns) while penalizing opponent traps.

## 4. Module Responsibilities

| Module | Responsibility |
|---|---|
| `domain/state.py` | Immutable `BoardState`, `Player`, `GameStatus`, `GameOutcome`, and ASCII rendering. |
| `domain/rules.py` | Precomputed 69 windows, gravity validation, legal column ordering, move application, and win/draw detection. |
| `ai/search.py` | Depth-limited minimax with alpha-beta pruning, terminal scoring, node counting, and root tie preservation. |
| `ai/heuristics.py` | Four independent evaluators and versioned `HeuristicConfig` weights. |
| `ai/agent.py` | Shared `ConnectFourAgent` interface consumed by both the Tkinter UI and batch runner. |
| `experiments/runner.py` | Balanced round-robin execution, depth benchmark, reproducible seed derivation, and Human-vs-AI persistence. |
| `experiments/records.py` | Append-only JSONL reading/writing and deterministic CSV summary generation. |
| `ui/app.py` | Tkinter game window, background search thread + queue polling, scoreboard, auto-alternation, and PNG export. |
| `cli.py` | CLI subcommands (`play`, `benchmark`, `experiment`, `summarize`, `replay`). |

## 5. Experiment Protocol

### AI-vs-AI Evaluation
The round-robin suite tests all 6 unique pairs among the 4 heuristics. Each pairing runs 100 games (50 with the first heuristic starting as Player 1 and 50 with the second heuristic starting), totaling 600 games (300 games per heuristic). Per-game RNG seeds are derived deterministically via SHA-256 from a recorded `master_seed` and `game_index`.

### Human-vs-AI Evaluation
The desktop UI supports playing against any of the four heuristics with configurable depth and starting side, plus an auto-alternation option across repeated games. Every completed match records mode, players, heuristic, search depth, seed, starting side, move sequence, winner, move count, elapsed time, and AI node counts to JSONL and refreshes derived CSV summaries.
