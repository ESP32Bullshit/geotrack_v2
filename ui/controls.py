"""
controls.py — Right-panel controls and metrics display for GeoTrack V2.

Contains five sections:
  1. Network Controls   — environment dropdown, add/remove node
  2. Packet Controls    — source/destination selection, algorithm, TTL, send/reset
  3. Benchmark Controls — config spinboxes + Run Benchmark button
  4. Metrics Display    — live read-only statistics
"""

import os
import random
import tkinter as tk
from tkinter import ttk

from simulator.environment import ENVIRONMENT_NAMES
from simulator.routing import STRATEGY_NAMES
from simulator.benchmark import BenchmarkRunner, DENSITY_NAMES
from ui.results_panel import ResultsPanel
from ui.charts import generate_all_charts


# ── Styling constants ────────────────────────────────────────────────────

_BG_PANEL    = "#F0F2F5"
_BG_SECTION  = "#FFFFFF"
_BG_INPUT    = "#FFFFFF"
_FG_TEXT     = "#2C3E50"
_FG_DIM      = "#7F8C8D"
_ACCENT      = "#2980B9"
_BTN_BG      = "#ECF0F1"
_BTN_ACTIVE  = "#D5DBDB"
_BTN_SEND    = "#27AE60"
_BTN_RESET   = "#E74C3C"
_BTN_ADD     = "#3498DB"
_BTN_REMOVE  = "#E74C3C"
_BTN_BENCH   = "#8E44AD"


class ControlPanel(tk.Frame):
    """Right-side panel with network/packet controls and metrics."""

    def __init__(self, parent, engine, graph_view, logger, **kwargs):
        kwargs.setdefault("bg", _BG_PANEL)
        super().__init__(parent, **kwargs)
        self.engine = engine
        self.graph_view = graph_view
        self.logger = logger

        self._selected_node = None  # currently selected node for removal

        self._build_network_section()
        self._build_packet_section()
        self._build_benchmark_section()
        self._build_metrics_section()

        # Update dropdowns with initial state
        self._refresh_node_dropdowns()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Section 1: Network Controls
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _build_network_section(self):
        frame = tk.LabelFrame(
            self,
            text=" Network Controls ",
            font=("Consolas", 10, "bold"),
            bg=_BG_SECTION,
            fg=_FG_TEXT,
            bd=1,
            relief=tk.GROOVE,
            padx=10,
            pady=8,
        )
        frame.pack(fill=tk.X, padx=8, pady=(8, 4))

        # Environment dropdown
        tk.Label(
            frame, text="Environment:", font=("Consolas", 9),
            bg=_BG_SECTION, fg=_FG_DIM,
        ).pack(anchor=tk.W)

        self._env_var = tk.StringVar(value=ENVIRONMENT_NAMES[0])
        env_combo = ttk.Combobox(
            frame,
            textvariable=self._env_var,
            values=ENVIRONMENT_NAMES,
            state="readonly",
            font=("Consolas", 9),
        )
        env_combo.pack(fill=tk.X, pady=(2, 8))
        env_combo.bind("<<ComboboxSelected>>", self._on_env_change)

        # Buttons row
        btn_frame = tk.Frame(frame, bg=_BG_SECTION)
        btn_frame.pack(fill=tk.X)

        self._make_button(btn_frame, "Add Node", _BTN_ADD, self._on_add_node).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4)
        )
        self._make_button(btn_frame, "Remove Node", _BTN_REMOVE, self._on_remove_node).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0)
        )

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Section 2: Packet Controls
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _build_packet_section(self):
        frame = tk.LabelFrame(
            self,
            text=" Packet Controls ",
            font=("Consolas", 10, "bold"),
            bg=_BG_SECTION,
            fg=_FG_TEXT,
            bd=1,
            relief=tk.GROOVE,
            padx=10,
            pady=8,
        )
        frame.pack(fill=tk.X, padx=8, pady=4)

        # Source dropdown
        tk.Label(
            frame, text="Source Node:", font=("Consolas", 9),
            bg=_BG_SECTION, fg=_FG_DIM,
        ).pack(anchor=tk.W)

        self._src_var = tk.StringVar()
        self._src_combo = ttk.Combobox(
            frame,
            textvariable=self._src_var,
            state="readonly",
            font=("Consolas", 9),
        )
        self._src_combo.pack(fill=tk.X, pady=(2, 6))
        self._src_combo.bind("<<ComboboxSelected>>", self._on_src_change)

        # Destination dropdown
        tk.Label(
            frame, text="Destination Node:", font=("Consolas", 9),
            bg=_BG_SECTION, fg=_FG_DIM,
        ).pack(anchor=tk.W)

        self._dst_var = tk.StringVar()
        self._dst_combo = ttk.Combobox(
            frame,
            textvariable=self._dst_var,
            state="readonly",
            font=("Consolas", 9),
        )
        self._dst_combo.pack(fill=tk.X, pady=(2, 6))
        self._dst_combo.bind("<<ComboboxSelected>>", self._on_dst_change)

        # Algorithm dropdown
        tk.Label(
            frame, text="Routing Algorithm:", font=("Consolas", 9),
            bg=_BG_SECTION, fg=_FG_DIM,
        ).pack(anchor=tk.W)

        self._algo_var = tk.StringVar(value=STRATEGY_NAMES[0])
        algo_combo = ttk.Combobox(
            frame,
            textvariable=self._algo_var,
            values=STRATEGY_NAMES,
            state="readonly",
            font=("Consolas", 9),
        )
        algo_combo.pack(fill=tk.X, pady=(2, 6))
        algo_combo.bind("<<ComboboxSelected>>", self._on_algo_change)

        # TTL spinbox
        ttl_row = tk.Frame(frame, bg=_BG_SECTION)
        ttl_row.pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            ttl_row, text="TTL:", font=("Consolas", 9),
            bg=_BG_SECTION, fg=_FG_DIM,
        ).pack(side=tk.LEFT)

        self._ttl_var = tk.IntVar(value=5)
        self._ttl_spin = tk.Spinbox(
            ttl_row,
            from_=1,
            to=10,
            textvariable=self._ttl_var,
            width=5,
            font=("Consolas", 9),
            bg=_BG_INPUT,
            fg=_FG_TEXT,
            buttonbackground=_BTN_BG,
            insertbackground=_FG_TEXT,
            bd=1,
            relief=tk.FLAT,
        )
        self._ttl_spin.pack(side=tk.LEFT, padx=(8, 0))

        # Buttons
        btn_frame = tk.Frame(frame, bg=_BG_SECTION)
        btn_frame.pack(fill=tk.X)

        self._send_btn = self._make_button(
            btn_frame, "Send Packet", _BTN_SEND, self._on_send_packet
        )
        self._send_btn.pack(fill=tk.X, pady=(0, 4))

        self._make_button(
            btn_frame, "Reset Simulation", _BTN_RESET, self._on_reset
        ).pack(fill=tk.X)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Section 3: Benchmark Controls
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _build_benchmark_section(self):
        frame = tk.LabelFrame(
            self,
            text=" Benchmark ",
            font=("Consolas", 10, "bold"),
            bg=_BG_SECTION,
            fg=_FG_TEXT,
            bd=1,
            relief=tk.GROOVE,
            padx=10,
            pady=8,
        )
        frame.pack(fill=tk.X, padx=8, pady=4)

        # Config grid
        cfg = tk.Frame(frame, bg=_BG_SECTION)
        cfg.pack(fill=tk.X, pady=(0, 6))

        # Row 1: Node Count + Runs
        row1 = tk.Frame(cfg, bg=_BG_SECTION)
        row1.pack(fill=tk.X, pady=2)

        tk.Label(row1, text="Nodes:", font=("Consolas", 9),
                 bg=_BG_SECTION, fg=_FG_DIM).pack(side=tk.LEFT)
        self._bench_nodes_var = tk.IntVar(value=15)
        tk.Spinbox(
            row1, from_=5, to=30, textvariable=self._bench_nodes_var,
            width=4, font=("Consolas", 9), bg=_BG_INPUT, fg=_FG_TEXT,
            buttonbackground=_BTN_BG, bd=1, relief=tk.FLAT,
        ).pack(side=tk.LEFT, padx=(4, 12))

        tk.Label(row1, text="Runs:", font=("Consolas", 9),
                 bg=_BG_SECTION, fg=_FG_DIM).pack(side=tk.LEFT)
        self._bench_runs_var = tk.IntVar(value=20)
        tk.Spinbox(
            row1, from_=5, to=50, textvariable=self._bench_runs_var,
            width=4, font=("Consolas", 9), bg=_BG_INPUT, fg=_FG_TEXT,
            buttonbackground=_BTN_BG, bd=1, relief=tk.FLAT,
        ).pack(side=tk.LEFT, padx=(4, 0))

        # Row 2: TTL + Max Forwards
        row2 = tk.Frame(cfg, bg=_BG_SECTION)
        row2.pack(fill=tk.X, pady=2)

        tk.Label(row2, text="TTL:", font=("Consolas", 9),
                 bg=_BG_SECTION, fg=_FG_DIM).pack(side=tk.LEFT)
        self._bench_ttl_var = tk.IntVar(value=5)
        tk.Spinbox(
            row2, from_=1, to=10, textvariable=self._bench_ttl_var,
            width=4, font=("Consolas", 9), bg=_BG_INPUT, fg=_FG_TEXT,
            buttonbackground=_BTN_BG, bd=1, relief=tk.FLAT,
        ).pack(side=tk.LEFT, padx=(4, 12))

        tk.Label(row2, text="Max Fwd:", font=("Consolas", 9),
                 bg=_BG_SECTION, fg=_FG_DIM).pack(side=tk.LEFT)
        self._bench_maxfwd_var = tk.IntVar(value=2)
        tk.Spinbox(
            row2, from_=1, to=5, textvariable=self._bench_maxfwd_var,
            width=4, font=("Consolas", 9), bg=_BG_INPUT, fg=_FG_TEXT,
            buttonbackground=_BTN_BG, bd=1, relief=tk.FLAT,
        ).pack(side=tk.LEFT, padx=(4, 0))

        # Row 3: Environment + Density
        row3 = tk.Frame(cfg, bg=_BG_SECTION)
        row3.pack(fill=tk.X, pady=2)

        tk.Label(row3, text="Env:", font=("Consolas", 9),
                 bg=_BG_SECTION, fg=_FG_DIM).pack(side=tk.LEFT)
        self._bench_env_var = tk.StringVar(value="Open Field")
        ttk.Combobox(
            row3, textvariable=self._bench_env_var,
            values=ENVIRONMENT_NAMES, state="readonly",
            font=("Consolas", 9), width=12,
        ).pack(side=tk.LEFT, padx=(4, 8))

        tk.Label(row3, text="Density:", font=("Consolas", 9),
                 bg=_BG_SECTION, fg=_FG_DIM).pack(side=tk.LEFT)
        self._bench_density_var = tk.StringVar(value="Medium")
        ttk.Combobox(
            row3, textvariable=self._bench_density_var,
            values=DENSITY_NAMES, state="readonly",
            font=("Consolas", 9), width=8,
        ).pack(side=tk.LEFT, padx=(4, 0))

        # Progress label
        self._bench_progress = tk.Label(
            frame, text="", font=("Consolas", 9),
            bg=_BG_SECTION, fg=_ACCENT,
        )
        self._bench_progress.pack(fill=tk.X, pady=(0, 4))

        # Run button
        self._bench_btn = self._make_button(
            frame, "▶  Run Benchmark", _BTN_BENCH, self._on_run_benchmark
        )
        self._bench_btn.pack(fill=tk.X)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Section 4: Metrics Display
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _build_metrics_section(self):
        frame = tk.LabelFrame(
            self,
            text=" Metrics ",
            font=("Consolas", 10, "bold"),
            bg=_BG_SECTION,
            fg=_FG_TEXT,
            bd=1,
            relief=tk.GROOVE,
            padx=10,
            pady=8,
        )
        frame.pack(fill=tk.X, padx=8, pady=(4, 8))

        self._metric_labels = {}
        metric_keys = [
            "Packets Sent",
            "Packets Delivered",
            "Delivery Rate",
            "Avg Hop Count",
            "Signal Loss Drops",
            "TTL Expiry Drops",
            "Duplicate Discards",
            "Avg Latency",
            "Forwarding Ops",
            "Estimated Energy",
        ]

        for key in metric_keys:
            row = tk.Frame(frame, bg=_BG_SECTION)
            row.pack(fill=tk.X, pady=1)

            tk.Label(
                row, text=f"{key}:", font=("Consolas", 9),
                bg=_BG_SECTION, fg=_FG_DIM, anchor=tk.W,
            ).pack(side=tk.LEFT)

            val_label = tk.Label(
                row, text="0", font=("Consolas", 9, "bold"),
                bg=_BG_SECTION, fg=_ACCENT, anchor=tk.E,
            )
            val_label.pack(side=tk.RIGHT)
            self._metric_labels[key] = val_label

    def refresh_metrics(self):
        """Update the metrics display from the engine's tracker."""
        snapshot = self.engine.metrics.snapshot()
        for key, label in self._metric_labels.items():
            label.configure(text=str(snapshot.get(key, "—")))

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Callbacks
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _on_env_change(self, _event=None):
        env_name = self._env_var.get()
        self.engine.set_environment(env_name)
        self.logger.log(f"Environment changed to: {env_name}", tag="system")
        self.graph_view.draw()

    def _on_algo_change(self, _event=None):
        algo_name = self._algo_var.get()
        kwargs = {}
        if algo_name == "Selective Flooding":
            kwargs["max_forwards"] = self._bench_maxfwd_var.get()
        self.engine.set_strategy(algo_name, **kwargs)
        self.logger.log(f"Algorithm changed to: {algo_name}", tag="system")

    def _on_add_node(self):
        # Place at a random position within the canvas
        x = random.randint(60, 740)
        y = random.randint(60, 540)
        node = self.engine.add_node(x, y)
        self.logger.log(f"Node {node.node_id} added at ({x}, {y})", tag="system")
        self._refresh_node_dropdowns()
        self.graph_view.draw()

    def _on_remove_node(self):
        # Remove the currently selected node (from graph_view selection)
        nid = self._selected_node
        if nid and nid in self.engine.nodes:
            self.engine.remove_node(nid)
            self._selected_node = None
            self.logger.log(f"Node {nid} removed", tag="system")
            self._refresh_node_dropdowns()
            self.graph_view.draw()
        else:
            self.logger.log("No node selected for removal", tag="drop")

    def _on_src_change(self, _event=None):
        self.graph_view.set_source(self._src_var.get())

    def _on_dst_change(self, _event=None):
        self.graph_view.set_destination(self._dst_var.get())

    def _on_send_packet(self):
        src = self._src_var.get()
        dst = self._dst_var.get()

        if not src or not dst:
            self.logger.log("Select both source and destination nodes", tag="drop")
            return
        if src == dst:
            self.logger.log("Source and destination must be different", tag="drop")
            return
        if src not in self.engine.nodes or dst not in self.engine.nodes:
            self.logger.log("Invalid node selection", tag="drop")
            return

        ttl = self._ttl_var.get()
        algo = self.engine.get_strategy_name()
        self.logger.log(
            f"Sending packet: {src} -> {dst}  (TTL={ttl}, {algo})",
            tag="system",
        )

        # Disable send button during animation
        self._send_btn.configure(state=tk.DISABLED)

        events = self.engine.send_packet(src, dst, ttl=ttl)
        self.logger.log_events(events)
        self.refresh_metrics()

        # Animate the events, then re-enable the button
        self.graph_view.animate_events(events, callback=self._on_anim_done)

    def _on_anim_done(self):
        """Called when packet animation finishes."""
        self._send_btn.configure(state=tk.NORMAL)

    def _on_reset(self):
        self.engine.reset()
        self.logger.log("Simulation reset", tag="system")
        self._refresh_node_dropdowns()
        self.refresh_metrics()
        self.graph_view._source_id = None
        self.graph_view._destination_id = None
        self.graph_view._selected_node = None
        self.graph_view.draw()

    # ── Benchmark ────────────────────────────────────────────────────────

    def _on_run_benchmark(self):
        """Run the automated benchmark and display results."""
        self._bench_btn.configure(state=tk.DISABLED)
        self._bench_progress.configure(text="Preparing benchmark...")
        self.update_idletasks()

        node_count = self._bench_nodes_var.get()
        num_runs = self._bench_runs_var.get()
        ttl = self._bench_ttl_var.get()
        env_name = self._bench_env_var.get()
        density = self._bench_density_var.get()
        max_fwd = self._bench_maxfwd_var.get()

        self.logger.log(
            f"Benchmark started: {node_count} nodes, {num_runs} runs, "
            f"TTL={ttl}, {env_name}, {density} density, max_fwd={max_fwd}",
            tag="system",
        )

        runner = BenchmarkRunner(
            node_count=node_count,
            num_runs=num_runs,
            ttl=ttl,
            env_name=env_name,
            density=density,
            max_forwards=max_fwd,
        )

        def progress_cb(algo, idx, total):
            self._bench_progress.configure(text=f"{algo}: {idx}/{total}")
            self.update_idletasks()

        # Run single-environment benchmark
        result = runner.run(progress_callback=progress_cb)

        self._bench_progress.configure(text="Running multi-environment...")
        self.update_idletasks()

        # Run multi-environment for Chart 3
        multi_results = runner.run_multi_environment(progress_callback=progress_cb)

        self._bench_progress.configure(text="✓ Benchmark complete!")
        self._bench_btn.configure(state=tk.NORMAL)

        self.logger.log("Benchmark complete — opening results", tag="system")

        # Determine output directory
        output_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "outputs",
        )
        os.makedirs(output_dir, exist_ok=True)

        # Store for chart generation
        self._last_result = result
        self._last_multi_results = multi_results
        self._output_dir = output_dir

        # Open results panel
        ResultsPanel(
            self.winfo_toplevel(),
            result,
            output_dir,
            on_generate_charts=self._generate_charts,
        )

    def _generate_charts(self):
        """Generate and display comparison charts."""
        self.logger.log("Generating comparison charts...", tag="system")

        charts = generate_all_charts(
            self._last_result,
            self._last_multi_results,
            self._output_dir,
        )

        for fig, path in charts:
            self.logger.log(f"Chart saved: {path}", tag="info")
            fig.show()

        self.logger.log("All charts generated", tag="system")

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Helpers
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _refresh_node_dropdowns(self):
        """Synchronise source/destination dropdowns with current nodes."""
        node_ids = sorted(self.engine.nodes.keys(), key=lambda x: int(x[1:]))
        self._src_combo["values"] = node_ids
        self._dst_combo["values"] = node_ids

        # Clear selection if the selected node was removed
        if self._src_var.get() not in node_ids:
            self._src_var.set("")
        if self._dst_var.get() not in node_ids:
            self._dst_var.set("")

    def on_node_selected(self, node_id):
        """Called by the graph view when a node is clicked."""
        self._selected_node = node_id

    def _make_button(self, parent, text, bg_color, command):
        """Create a styled button."""
        btn = tk.Button(
            parent,
            text=text,
            font=("Consolas", 9, "bold"),
            bg=bg_color,
            fg="#FFFFFF",
            activebackground=_BTN_ACTIVE,
            activeforeground=_FG_TEXT,
            bd=0,
            padx=10,
            pady=5,
            cursor="hand2",
            command=command,
        )
        return btn
