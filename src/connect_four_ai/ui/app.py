"""Tkinter desktop interface for Human-vs-AI Connect Four gameplay and recording."""

from __future__ import annotations

import csv
import queue
import sys
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

from connect_four_ai.ai.agent import AgentConfig, ConnectFourAgent
from connect_four_ai.ai.heuristics import HEURISTIC_DESCRIPTIONS, HEURISTICS
from connect_four_ai.ai.search import SearchResult
from connect_four_ai.domain.rules import apply_move, evaluate_outcome
from connect_four_ai.domain.state import (
    COLS,
    EMPTY,
    ROWS,
    BoardState,
    GameOutcome,
    GameStatus,
    Player,
)
from connect_four_ai.experiments.records import load_game_records, summarize_human_vs_ai
from connect_four_ai.experiments.runner import record_human_vs_ai_game

CELL_SIZE = 78
PAD = 18
TOP_PREVIEW_H = 56
BOARD_WIDTH = COLS * CELL_SIZE + PAD * 2
BOARD_HEIGHT = ROWS * CELL_SIZE + PAD * 2 + TOP_PREVIEW_H

BG_WINDOW = "#0F172A"
BG_PANEL = "#1E293B"
BG_BOARD = "#1D4ED8"
BG_SLOT = "#0B1220"
FG_TEXT = "#F8FAFC"
FG_MUTED = "#94A3B8"
COLOR_P1 = "#EF4444"
COLOR_P2 = "#FACC15"
COLOR_WIN_RING = "#22C55E"
COLOR_LAST_RING = "#E2E8F0"


def _enable_dpi_awareness() -> None:
    """Improve font and window sharpness on Windows high-DPI displays."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def load_best_heuristic_from_csv(summary_csv: Path) -> str | None:
    """Return the top-ranked heuristic from an AI-vs-AI summary CSV, if present."""
    if not summary_csv.exists():
        return None
    try:
        with summary_csv.open("r", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
    except OSError:
        return None
    if not rows:
        return None
    top_name = rows[0].get("heuristic", "").strip()
    return top_name if top_name in HEURISTICS else None


class ConnectFourApp:
    """Interactive Tkinter application connecting human input to ConnectFourAgent."""

    def __init__(
        self,
        root: tk.Tk,
        *,
        initial_heuristic: str | None = None,
        initial_depth: int = 5,
        initial_starter: str = "human",
        results_dir: Path = Path("results/human_vs_ai"),
        screenshots_dir: Path = Path("screenshots"),
        ai_summary_csv: Path = Path("results/ai_vs_ai/summary_overall.csv"),
    ) -> None:
        self.root = root
        self.results_dir = results_dir
        self.screenshots_dir = screenshots_dir
        self.best_heuristic = load_best_heuristic_from_csv(ai_summary_csv)

        default_heuristic = (
            initial_heuristic
            if initial_heuristic in HEURISTICS
            else (self.best_heuristic or "fork_and_defense")
        )

        self.root.title("Connect Four AI — Adversarial Search")
        self.root.configure(bg=BG_WINDOW)
        self.root.resizable(False, False)

        # Game session state
        self._state = BoardState.initial(starting_player=Player.PLAYER_1)
        self._outcome = evaluate_outcome(self._state)
        self._human_started = initial_starter == "human"
        self._human_player = Player.PLAYER_1 if self._human_started else Player.PLAYER_2
        self._ai_player = self._human_player.opponent
        self._ai_thinking = False
        self._ai_nodes_total = 0
        self._game_start_ts = time.perf_counter()
        self._game_generation = 0
        self._hover_col: int | None = None
        self._ai_queue: queue.Queue[tuple[int, SearchResult | Exception]] = queue.Queue()

        # Tk variables
        self.heuristic_var = tk.StringVar(value=default_heuristic)
        self.depth_var = tk.IntVar(value=max(1, min(7, initial_depth)))
        self.starter_var = tk.StringVar(value="human" if self._human_started else "ai")
        self.auto_alternate_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="")
        self.metrics_var = tk.StringVar(value="AI Search: ready")
        self.heuristic_desc_var = tk.StringVar(value="")

        self._build_layout()
        self._bind_events()
        self._refresh_scoreboard()
        self.start_new_game(alternate=False)
        self.root.after(40, self._poll_ai_queue)

    def _heuristic_label(self, name: str) -> str:
        if self.best_heuristic and name == self.best_heuristic:
            return f"{name} ★ (Best AI-vs-AI)"
        return name

    def _selected_heuristic_key(self) -> str:
        raw = self.heuristic_var.get()
        return raw.split(" ", 1)[0].strip()

    def _build_layout(self) -> None:
        outer = tk.Frame(self.root, bg=BG_WINDOW, padx=16, pady=14)
        outer.pack(fill=tk.BOTH, expand=True)

        # Top control bar
        controls = tk.Frame(outer, bg=BG_PANEL, padx=12, pady=10)
        controls.pack(fill=tk.X, pady=(0, 12))

        tk.Label(
            controls,
            text="Heuristic:",
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(0, 6))

        heuristic_options = [self._heuristic_label(h) for h in HEURISTICS]
        self.heuristic_var.set(self._heuristic_label(self.heuristic_var.get()))
        self.heuristic_combo = ttk.Combobox(
            controls,
            textvariable=self.heuristic_var,
            values=heuristic_options,
            state="readonly",
            width=30,
        )
        self.heuristic_combo.grid(row=0, column=1, padx=(0, 14))
        self.heuristic_combo.bind("<<ComboboxSelected>>", self._on_config_changed)

        tk.Label(
            controls,
            text="Depth:",
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=2, sticky="w", padx=(0, 6))

        self.depth_spin = ttk.Spinbox(
            controls,
            from_=1,
            to=7,
            textvariable=self.depth_var,
            width=4,
        )
        self.depth_spin.grid(row=0, column=3, padx=(0, 14))

        tk.Label(
            controls,
            text="First Mover:",
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=4, sticky="w", padx=(0, 6))

        starter_combo = ttk.Combobox(
            controls,
            textvariable=self.starter_var,
            values=["human", "ai"],
            state="readonly",
            width=8,
        )
        starter_combo.grid(row=0, column=5, padx=(0, 12))

        tk.Checkbutton(
            controls,
            text="Auto-alternate starter",
            variable=self.auto_alternate_var,
            bg=BG_PANEL,
            fg=FG_TEXT,
            selectcolor=BG_WINDOW,
            activebackground=BG_PANEL,
            activeforeground=FG_TEXT,
            font=("Segoe UI", 9),
        ).grid(row=0, column=6, padx=(0, 14))

        tk.Button(
            controls,
            text="New Game",
            command=lambda: self.start_new_game(alternate=False),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).grid(row=0, column=7, padx=(0, 8))

        tk.Button(
            controls,
            text="Save Snapshot",
            command=self.save_snapshot,
            bg="#0EA5E9",
            fg="#FFFFFF",
            activebackground="#0284C7",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).grid(row=0, column=8)

        # Main split: Left = Board + Status, Right = Scoreboard & Controls Help
        main = tk.Frame(outer, bg=BG_WINDOW)
        main.pack(fill=tk.BOTH, expand=True)

        board_col = tk.Frame(main, bg=BG_WINDOW)
        board_col.pack(side=tk.LEFT, padx=(0, 16))

        self.status_banner = tk.Label(
            board_col,
            textvariable=self.status_var,
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=("Segoe UI", 12, "bold"),
            padx=12,
            pady=8,
            anchor="w",
        )
        self.status_banner.pack(fill=tk.X, pady=(0, 8))

        self.canvas = tk.Canvas(
            board_col,
            width=BOARD_WIDTH,
            height=BOARD_HEIGHT,
            bg=BG_WINDOW,
            highlightthickness=0,
        )
        self.canvas.pack()

        self.metrics_label = tk.Label(
            board_col,
            textvariable=self.metrics_var,
            bg=BG_WINDOW,
            fg=FG_MUTED,
            font=("Consolas", 9),
            anchor="w",
        )
        self.metrics_label.pack(fill=tk.X, pady=(8, 0))

        side = tk.Frame(main, bg=BG_PANEL, padx=14, pady=12, width=320)
        side.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        tk.Label(
            side,
            text="Active Heuristic",
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=("Segoe UI", 11, "bold"),
            anchor="w",
        ).pack(fill=tk.X)

        tk.Label(
            side,
            textvariable=self.heuristic_desc_var,
            bg=BG_PANEL,
            fg=FG_MUTED,
            font=("Segoe UI", 9),
            wraplength=290,
            justify=tk.LEFT,
            anchor="w",
        ).pack(fill=tk.X, pady=(4, 12))

        tk.Label(
            side,
            text="Human vs AI Recorded Scores",
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=("Segoe UI", 11, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 6))

        self.scoreboard_text = tk.Text(
            side,
            width=38,
            height=15,
            bg=BG_SLOT,
            fg=FG_TEXT,
            font=("Consolas", 9),
            relief=tk.FLAT,
            padx=8,
            pady=8,
            state=tk.DISABLED,
        )
        self.scoreboard_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        tk.Label(
            side,
            text="Legend & Shortcuts",
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        ).pack(fill=tk.X)
        tk.Label(
            side,
            text=(
                "• Red disc = Player 1 (moves first)\n"
                "• Yellow disc = Player 2 (moves second)\n"
                "• Click any column or press keys 1–7 to play\n"
                "• Completed games auto-save to JSONL & CSV"
            ),
            bg=BG_PANEL,
            fg=FG_MUTED,
            font=("Segoe UI", 9),
            justify=tk.LEFT,
            anchor="w",
        ).pack(fill=tk.X, pady=(4, 0))

    def _bind_events(self) -> None:
        self.canvas.bind("<Motion>", self._on_mouse_move)
        self.canvas.bind("<Leave>", self._on_mouse_leave)
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        for col in range(COLS):
            self.root.bind(str(col + 1), lambda _e, c=col: self.handle_human_move(c))

    def _on_config_changed(self, _event: object = None) -> None:
        self._update_heuristic_description()

    def _update_heuristic_description(self) -> None:
        key = self._selected_heuristic_key()
        desc = HEURISTIC_DESCRIPTIONS.get(key, "")
        if self.best_heuristic and key == self.best_heuristic:
            desc = f"[Best from AI-vs-AI] {desc}"
        self.heuristic_desc_var.set(desc)

    def start_new_game(self, *, alternate: bool = False) -> None:
        """Reset board state for a fresh Human-vs-AI match."""
        self._game_generation += 1
        self._ai_thinking = False
        if alternate and self.auto_alternate_var.get():
            next_starter = "ai" if self._human_started else "human"
            self.starter_var.set(next_starter)

        self._human_started = self.starter_var.get() == "human"
        self._human_player = Player.PLAYER_1 if self._human_started else Player.PLAYER_2
        self._ai_player = self._human_player.opponent
        self._state = BoardState.initial(starting_player=Player.PLAYER_1)
        self._outcome = evaluate_outcome(self._state)
        self._ai_nodes_total = 0
        self._game_start_ts = time.perf_counter()

        self._update_heuristic_description()
        self._draw_board()

        if self._state.current_player is self._ai_player:
            self._schedule_ai_turn()
        else:
            color = "Red" if self._human_player is Player.PLAYER_1 else "Yellow"
            self.status_var.set(f"Your turn ({color}) — click a column or press 1–7")
            self.metrics_var.set("AI Search: waiting for human opening move")

    def _col_from_x(self, x: int) -> int | None:
        col = (x - PAD) // CELL_SIZE
        if 0 <= col < COLS:
            return col
        return None

    def _on_mouse_move(self, event: tk.Event[tk.Canvas]) -> None:
        col = self._col_from_x(event.x)
        if col != self._hover_col:
            self._hover_col = col
            self._draw_board()

    def _on_mouse_leave(self, _event: tk.Event[tk.Canvas]) -> None:
        if self._hover_col is not None:
            self._hover_col = None
            self._draw_board()

    def _on_canvas_click(self, event: tk.Event[tk.Canvas]) -> None:
        col = self._col_from_x(event.x)
        if col is not None:
            self.handle_human_move(col)

    def handle_human_move(self, col: int) -> bool:
        """Attempt to apply a human move in ``col``; return True if accepted."""
        if (
            self._ai_thinking
            or self._outcome.is_terminal
            or self._state.current_player is not self._human_player
        ):
            return False
        if not 0 <= col < COLS or self._state.is_column_full(col):
            return False

        self._state = apply_move(self._state, col)
        self._outcome = evaluate_outcome(self._state)
        self._draw_board()

        if self._outcome.is_terminal:
            self._finish_game()
        else:
            self._schedule_ai_turn()
        return True

    def _schedule_ai_turn(self) -> None:
        self._ai_thinking = True
        heuristic_key = self._selected_heuristic_key()
        depth = max(1, min(7, int(self.depth_var.get())))
        generation = self._game_generation
        snapshot_state = self._state

        ai_color = "Red" if self._ai_player is Player.PLAYER_1 else "Yellow"
        self.status_var.set(f"AI ({heuristic_key}, {ai_color}, d={depth}) is thinking...")
        self._draw_board()

        def worker() -> None:
            try:
                agent = ConnectFourAgent(AgentConfig(heuristic_name=heuristic_key, depth=depth))
                res = agent.choose_move(snapshot_state)
                self._ai_queue.put((generation, res))
            except Exception as exc:  # pragma: no cover - defensive guard
                self._ai_queue.put((generation, exc))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_ai_queue(self) -> None:
        try:
            while True:
                generation, payload = self._ai_queue.get_nowait()
                if generation != self._game_generation:
                    continue
                if isinstance(payload, Exception):
                    self._ai_thinking = False
                    messagebox.showerror("AI Search Error", str(payload))
                    continue
                self._apply_ai_result(payload)
        except queue.Empty:
            pass
        self.root.after(40, self._poll_ai_queue)

    def _apply_ai_result(self, result: SearchResult) -> None:
        self._ai_thinking = False
        if self._outcome.is_terminal or self._state.current_player is not self._ai_player:
            return

        self._ai_nodes_total += result.nodes_visited
        self._state = apply_move(self._state, result.column)
        self._outcome = evaluate_outcome(self._state)

        self.metrics_var.set(
            f"AI chose col {result.column + 1} | score={result.score} | "
            f"nodes={result.nodes_visited:,} | {result.elapsed_ms:.1f} ms"
        )
        self._draw_board()

        if self._outcome.is_terminal:
            self._finish_game()
        else:
            color = "Red" if self._human_player is Player.PLAYER_1 else "Yellow"
            self.status_var.set(f"Your turn ({color}) — click a column or press 1–7")

    def _finish_game(self) -> None:
        elapsed = time.perf_counter() - self._game_start_ts
        heuristic_key = self._selected_heuristic_key()
        depth = max(1, min(7, int(self.depth_var.get())))

        record, _, _ = record_human_vs_ai_game(
            self.results_dir,
            human_started=self._human_started,
            ai_heuristic=heuristic_key,
            search_depth=depth,
            move_sequence=list(self._state.move_history),
            outcome_status=self._outcome.status,
            winner=self._outcome.winner,
            elapsed_seconds=elapsed,
            ai_nodes=self._ai_nodes_total,
        )

        if self._outcome.status is GameStatus.DRAW:
            headline = f"Draw after {record.move_count} moves!"
        elif self._outcome.winner is self._human_player:
            headline = f"You win in {record.move_count} moves!"
        else:
            headline = f"AI ({heuristic_key}) wins in {record.move_count} moves!"

        next_note = " (Next game will alternate starter)" if self.auto_alternate_var.get() else ""
        self.status_var.set(f"{headline} Saved {record.game_id}.{next_note}")
        self._refresh_scoreboard()
        self._draw_board()

        if self.auto_alternate_var.get():
            next_starter = "ai" if self._human_started else "human"
            self.starter_var.set(next_starter)

    def _refresh_scoreboard(self) -> None:
        jsonl_path = self.results_dir / "games.jsonl"
        records = load_game_records(jsonl_path)
        rows = summarize_human_vs_ai(records)

        lines: list[str] = []
        if not rows:
            lines.append("No human-vs-AI games recorded yet.")
            lines.append("")
            lines.append("Play against each of the four")
            lines.append("heuristics to populate records.")
        else:
            lines.append(f"{'Heuristic':<18} {'G':>2} {'H':>2} {'AI':>2} {'D':>2} {'AI W:L':>7}")
            lines.append("-" * 37)
            for r in rows:
                name = r["heuristic"]
                tag = "*" if name == self.best_heuristic else " "
                lines.append(
                    f"{tag}{name[:17]:<17} {r['games']:>2} "
                    f"{r['human_wins']:>2} {r['ai_wins']:>2} {r['draws']:>2} "
                    f"{str(r['ai_wl_ratio']):>7}"
                )

        self.scoreboard_text.configure(state=tk.NORMAL)
        self.scoreboard_text.delete("1.0", tk.END)
        self.scoreboard_text.insert("1.0", "\n".join(lines))
        self.scoreboard_text.configure(state=tk.DISABLED)

    def _draw_board(self) -> None:
        self.canvas.delete("all")

        # Column labels 1..7 at the very top
        for col in range(COLS):
            cx = PAD + col * CELL_SIZE + CELL_SIZE // 2
            self.canvas.create_text(
                cx,
                14,
                text=str(col + 1),
                fill=FG_MUTED,
                font=("Segoe UI", 10, "bold"),
            )

        # Hover preview piece above board when human can move
        if (
            self._hover_col is not None
            and not self._ai_thinking
            and not self._outcome.is_terminal
            and self._state.current_player is self._human_player
            and not self._state.is_column_full(self._hover_col)
        ):
            cx = PAD + self._hover_col * CELL_SIZE + CELL_SIZE // 2
            cy = TOP_PREVIEW_H // 2 + 8
            r = CELL_SIZE // 2 - 12
            preview_color = COLOR_P1 if self._human_player is Player.PLAYER_1 else COLOR_P2
            self.canvas.create_oval(
                cx - r,
                cy - r,
                cx + r,
                cy + r,
                fill=preview_color,
                outline="",
            )

        # Blue board frame
        board_top = TOP_PREVIEW_H
        self.canvas.create_rectangle(
            PAD - 6,
            board_top,
            BOARD_WIDTH - PAD + 6,
            BOARD_HEIGHT - PAD + 6,
            fill=BG_BOARD,
            outline="#1E3A8A",
            width=3,
        )

        winning_set = set(self._outcome.winning_cells)
        last_move = self._state.last_move

        for row in range(ROWS):
            for col in range(COLS):
                x0 = PAD + col * CELL_SIZE + 8
                y0 = board_top + PAD // 2 + row * CELL_SIZE + 8
                x1 = x0 + CELL_SIZE - 16
                y1 = y0 + CELL_SIZE - 16

                val = self._state.cell(row, col)
                fill = BG_SLOT
                outline = "#1E3A8A"
                width = 2

                if val == int(Player.PLAYER_1):
                    fill = COLOR_P1
                elif val == int(Player.PLAYER_2):
                    fill = COLOR_P2

                if (row, col) in winning_set:
                    outline = COLOR_WIN_RING
                    width = 5
                elif last_move == (row, col):
                    outline = COLOR_LAST_RING
                    width = 3

                self.canvas.create_oval(
                    x0,
                    y0,
                    x1,
                    y1,
                    fill=fill,
                    outline=outline,
                    width=width,
                )

    def save_snapshot(self) -> Path:
        """Save a crisp PNG snapshot of the current game window or rendered board."""
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        heuristic_key = self._selected_heuristic_key()
        out_path = self.screenshots_dir / f"gameplay_{heuristic_key}_{stamp}.png"

        try:
            from PIL import ImageGrab

            self.root.update_idletasks()
            x0 = self.root.winfo_rootx()
            y0 = self.root.winfo_rooty()
            x1 = x0 + self.root.winfo_width()
            y1 = y0 + self.root.winfo_height()
            img = ImageGrab.grab(bbox=(x0, y0, x1, y1))
            img.save(out_path)
        except Exception:
            # Fallback: render clean vector PNG directly from current BoardState if Pillow is installed,
            # or save PostScript if running with pure stdlib.
            try:
                out_path = render_board_png(
                    self._state,
                    out_path,
                    title=f"Connect Four ({heuristic_key}, depth={self.depth_var.get()})",
                    subtitle=self.status_var.get(),
                    winning_cells=self._outcome.winning_cells,
                )
            except Exception:
                eps_path = out_path.with_suffix(".eps")
                self.canvas.postscript(file=str(eps_path), colormode="color")
                out_path = eps_path

        self.metrics_var.set(f"Saved snapshot -> {out_path}")
        return out_path


def render_board_png(
    state: BoardState,
    out_path: Path,
    *,
    title: str = "Connect Four",
    subtitle: str = "",
    winning_cells: tuple[tuple[int, int], ...] = (),
) -> Path:
    """Render a crisp high-resolution PNG snapshot of a Connect Four board state."""
    from PIL import Image, ImageDraw, ImageFont

    cell = 90
    pad = 24
    header_h = 88
    width = COLS * cell + pad * 2
    height = ROWS * cell + pad * 2 + header_h

    img = Image.new("RGB", (width, height), "#0F172A")
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype("arial.ttf", 24)
        font_sub = ImageFont.truetype("arial.ttf", 16)
    except OSError:
        font_title = ImageFont.load_default()
        font_sub = ImageFont.load_default()

    draw.text((pad, 18), title, fill="#F8FAFC", font=font_title)
    if subtitle:
        draw.text((pad, 52), subtitle, fill="#CBD5E1", font=font_sub)

    draw.rounded_rectangle(
        (pad - 6, header_h, width - pad + 6, height - pad + 6),
        radius=16,
        fill="#1D4ED8",
        outline="#1E3A8A",
        width=4,
    )

    winning_set = set(winning_cells)
    for row in range(ROWS):
        for col in range(COLS):
            x0 = pad + col * cell + 10
            y0 = header_h + pad // 2 + row * cell + 10
            x1 = x0 + cell - 20
            y1 = y0 + cell - 20

            val = state.cell(row, col)
            fill = "#0B1220"
            outline = "#1E3A8A"
            w = 2
            if val == int(Player.PLAYER_1):
                fill = "#EF4444"
            elif val == int(Player.PLAYER_2):
                fill = "#FACC15"

            if (row, col) in winning_set:
                outline = "#22C55E"
                w = 6
            elif state.last_move == (row, col):
                outline = "#E2E8F0"
                w = 4

            draw.ellipse((x0, y0, x1, y1), fill=fill, outline=outline, width=w)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def launch_gui(
    *,
    heuristic: str | None = None,
    depth: int = 5,
    starter: str = "human",
    results_dir: Path = Path("results/human_vs_ai"),
    screenshots_dir: Path = Path("screenshots"),
    ai_summary_csv: Path = Path("results/ai_vs_ai/summary_overall.csv"),
) -> None:
    """Start the Tkinter Connect Four Human-vs-AI window."""
    _enable_dpi_awareness()
    root = tk.Tk()
    ConnectFourApp(
        root,
        initial_heuristic=heuristic,
        initial_depth=depth,
        initial_starter=starter,
        results_dir=results_dir,
        screenshots_dir=screenshots_dir,
        ai_summary_csv=ai_summary_csv,
    )
    root.mainloop()
