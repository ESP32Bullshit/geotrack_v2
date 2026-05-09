"""
results_panel.py — Side-by-side benchmark comparison table for GeoTrack V2.

Opens in a Toplevel window after a benchmark completes.  Shows metrics
for both algorithms with the winning value highlighted.
"""

import os
import csv
import tkinter as tk
from tkinter import ttk


# ── Styling ─────────────────────────────────────────────────────────────

_BG        = "#F0F2F5"
_BG_WHITE  = "#FFFFFF"
_FG        = "#2C3E50"
_FG_DIM    = "#7F8C8D"
_ACCENT    = "#2980B9"
_GREEN     = "#27AE60"
_BLUE      = "#3498DB"

# Metrics to display (in order) and whether "higher is better"
_METRICS = [
    ("Delivery Rate",       True),
    ("Avg Hop Count",       False),  # fewer hops = better
    ("Forwarding Overhead", False),  # fewer ops  = better
    ("Duplicate Packets",   False),
    ("Packets Dropped",     False),
    ("Estimated Energy",    False),
    ("Avg Latency",         False),
    ("Integrity Failures",  False),
]


class ResultsPanel(tk.Toplevel):
    """Toplevel window displaying a side-by-side benchmark comparison."""

    def __init__(self, parent, result, output_dir, on_generate_charts=None):
        super().__init__(parent)
        self.title("Benchmark Results — Algorithm Comparison")
        self.configure(bg=_BG)
        self.geometry("680x560")
        self.resizable(True, True)

        self._result = result
        self._output_dir = output_dir
        self._on_generate_charts = on_generate_charts

        self._build_header()
        self._build_config_info()
        self._build_table()
        self._build_buttons()

        # Centre on screen
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"+{x}+{y}")

    # ── Header ───────────────────────────────────────────────────────────

    def _build_header(self):
        header = tk.Frame(self, bg=_BG)
        header.pack(fill=tk.X, padx=16, pady=(16, 4))

        tk.Label(
            header,
            text="📊  Benchmark Results",
            font=("Segoe UI", 16, "bold"),
            bg=_BG, fg=_FG,
        ).pack(side=tk.LEFT)

        tk.Label(
            header,
            text=self._result.timestamp,
            font=("Consolas", 10),
            bg=_BG, fg=_FG_DIM,
        ).pack(side=tk.RIGHT)

    # ── Config summary ───────────────────────────────────────────────────

    def _build_config_info(self):
        r = self._result
        info_text = (
            f"Nodes: {r.node_count}   |   Runs: {r.num_runs}   |   "
            f"TTL: {r.ttl}   |   Environment: {r.environment}   |   "
            f"Density: {r.density}   |   Max Forwards: {r.max_forwards}"
        )
        tk.Label(
            self, text=info_text,
            font=("Consolas", 9),
            bg=_BG, fg=_FG_DIM,
        ).pack(padx=16, pady=(0, 10))

    # ── Table ────────────────────────────────────────────────────────────

    def _build_table(self):
        table_frame = tk.Frame(self, bg=_BG_WHITE, bd=1, relief=tk.SOLID)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=4)

        # Configure treeview style
        style = ttk.Style()
        style.configure(
            "Results.Treeview",
            background=_BG_WHITE,
            foreground=_FG,
            fieldbackground=_BG_WHITE,
            font=("Consolas", 10),
            rowheight=28,
        )
        style.configure(
            "Results.Treeview.Heading",
            font=("Consolas", 10, "bold"),
            background="#ECF0F1",
            foreground=_FG,
        )
        style.map(
            "Results.Treeview",
            background=[("selected", "#D5E8F0")],
        )

        columns = ("metric", "controlled", "selective", "winner")
        self._tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            style="Results.Treeview",
        )

        self._tree.heading("metric",     text="Metric")
        self._tree.heading("controlled", text="Controlled Flooding")
        self._tree.heading("selective",  text="Selective Flooding")
        self._tree.heading("winner",     text="Winner")

        self._tree.column("metric",     width=180, anchor=tk.W)
        self._tree.column("controlled", width=160, anchor=tk.CENTER)
        self._tree.column("selective",  width=160, anchor=tk.CENTER)
        self._tree.column("winner",     width=120, anchor=tk.CENTER)

        # Tag for highlighting
        self._tree.tag_configure("cf_wins", foreground=_BLUE)
        self._tree.tag_configure("sf_wins", foreground=_GREEN)
        self._tree.tag_configure("tie",     foreground=_FG_DIM)

        cf = self._result.controlled_flooding
        sf = self._result.selective_flooding

        for metric_name, higher_is_better in _METRICS:
            cf_val = cf.get(metric_name, 0)
            sf_val = sf.get(metric_name, 0)

            # Determine winner
            if higher_is_better:
                if cf_val > sf_val:
                    winner, tag = "Controlled", "cf_wins"
                elif sf_val > cf_val:
                    winner, tag = "Selective", "sf_wins"
                else:
                    winner, tag = "Tie", "tie"
            else:
                if cf_val < sf_val:
                    winner, tag = "Controlled", "cf_wins"
                elif sf_val < cf_val:
                    winner, tag = "Selective", "sf_wins"
                else:
                    winner, tag = "Tie", "tie"

            # Format display values
            cf_disp = self._format_val(metric_name, cf_val)
            sf_disp = self._format_val(metric_name, sf_val)

            self._tree.insert(
                "", tk.END,
                values=(metric_name, cf_disp, sf_disp, winner),
                tags=(tag,),
            )

        self._tree.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

    @staticmethod
    def _format_val(metric_name, value):
        """Format a metric value for display."""
        if metric_name == "Delivery Rate":
            return f"{value:.1f}%"
        elif metric_name in ("Avg Hop Count", "Avg Latency"):
            return f"{value:.2f}"
        else:
            return str(value)

    # ── Buttons ──────────────────────────────────────────────────────────

    def _build_buttons(self):
        btn_frame = tk.Frame(self, bg=_BG)
        btn_frame.pack(fill=tk.X, padx=16, pady=(8, 16))

        tk.Button(
            btn_frame,
            text="📈  Generate Charts",
            font=("Consolas", 10, "bold"),
            bg=_GREEN, fg="#FFFFFF",
            activebackground="#219A52",
            bd=0, padx=16, pady=8,
            cursor="hand2",
            command=self._on_charts_click,
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            btn_frame,
            text="💾  Export CSV",
            font=("Consolas", 10, "bold"),
            bg=_BLUE, fg="#FFFFFF",
            activebackground="#2471A3",
            bd=0, padx=16, pady=8,
            cursor="hand2",
            command=self._on_export_click,
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            btn_frame,
            text="Close",
            font=("Consolas", 10),
            bg="#ECF0F1", fg=_FG,
            activebackground="#D5DBDB",
            bd=0, padx=16, pady=8,
            cursor="hand2",
            command=self.destroy,
        ).pack(side=tk.RIGHT)

    def _on_charts_click(self):
        if self._on_generate_charts:
            self._on_generate_charts()

    def _on_export_click(self):
        """Export the comparison table as a CSV file."""
        os.makedirs(self._output_dir, exist_ok=True)
        path = os.path.join(self._output_dir, "benchmark_results.csv")

        cf = self._result.controlled_flooding
        sf = self._result.selective_flooding

        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["Metric", "Controlled Flooding", "Selective Flooding"])
            for metric_name, _ in _METRICS:
                writer.writerow([
                    metric_name,
                    cf.get(metric_name, 0),
                    sf.get(metric_name, 0),
                ])

        # Quick feedback
        self.title(f"Benchmark Results — Exported to {path}")
