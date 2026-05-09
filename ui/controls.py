"""
controls.py — Right-panel controls and metrics display for GeoTrack V2.

Contains three sections:
  1. Network Controls   — environment dropdown, add/remove node
  2. Packet Controls    — source/destination selection, TTL, send/reset
  3. Metrics Display    — live read-only statistics
"""

import random
import tkinter as tk
from tkinter import ttk

from simulator.environment import ENVIRONMENT_NAMES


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
    #  Section 3: Metrics Display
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
        self.logger.log(
            f"Sending packet: {src} -> {dst}  (TTL={ttl})",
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
