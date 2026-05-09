"""
main.py — Entry point for GeoTrack V2: Interactive Secure Multi-Hop LoRa
Network Simulator.

Assembles the simulation engine, graph canvas, control panel, and log panel
into a single tkinter application window.
"""

import os
import sys
import tkinter as tk
from tkinter import ttk

from simulator.routing import SimulationEngine
from ui.graph_view import GraphView
from ui.controls import ControlPanel
from ui.logger import LogPanel


# ── Window constants ────────────────────────────────────────────────────

_WINDOW_TITLE = "GeoTrack V2 — LoRa Mesh Network Simulator"
_MIN_WIDTH    = 1280
_MIN_HEIGHT   = 800
_BG           = "#F0F2F5"


# ── ttk theme for dark comboboxes ────────────────────────────────────────

def _apply_dark_theme(root):
    """Configure ttk styles to match the dark colour scheme."""
    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure(
        "TCombobox",
        fieldbackground="#FFFFFF",
        background="#FFFFFF",
        foreground="#2C3E50",
        arrowcolor="#2C3E50",
        borderwidth=1,
        relief="flat",
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", "#FFFFFF")],
        foreground=[("readonly", "#2C3E50")],
        selectbackground=[("readonly", "#D5E8F0")],
        selectforeground=[("readonly", "#2C3E50")],
    )

    # Spinbox style
    style.configure(
        "TSpinbox",
        fieldbackground="#FFFFFF",
        background="#FFFFFF",
        foreground="#2C3E50",
        arrowcolor="#2C3E50",
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Application Assembly
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def main():
    root = tk.Tk()
    root.title(_WINDOW_TITLE)
    root.configure(bg=_BG)
    root.minsize(_MIN_WIDTH, _MIN_HEIGHT)

    # Centre on screen
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    x = (screen_w - _MIN_WIDTH) // 2
    y = (screen_h - _MIN_HEIGHT) // 2
    root.geometry(f"{_MIN_WIDTH}x{_MIN_HEIGHT}+{x}+{y}")

    _apply_dark_theme(root)

    # ── Create the simulation engine ─────────────────────────────────────
    engine = SimulationEngine()

    # ── Ensure outputs directory exists ──────────────────────────────────
    outputs_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")
    os.makedirs(outputs_dir, exist_ok=True)

    # ── Layout: left canvas (70%) | right panel (30%) ────────────────────
    main_pane = tk.PanedWindow(
        root,
        orient=tk.HORIZONTAL,
        bg=_BG,
        sashwidth=4,
        sashrelief=tk.FLAT,
    )
    main_pane.pack(fill=tk.BOTH, expand=True)

    # -- Left: Graph canvas --
    left_frame = tk.Frame(main_pane, bg=_BG)
    main_pane.add(left_frame, stretch="always")

    # -- Right: Controls + Log --
    right_frame = tk.Frame(main_pane, bg=_BG, width=380)
    main_pane.add(right_frame, stretch="never")

    # ── Build the log panel (goes in the right frame, bottom) ────────────
    logger = LogPanel(right_frame, bg=_BG)

    # ── Build the graph view (left) ──────────────────────────────────────
    graph_view = GraphView(left_frame, engine, logger=logger, bg=_BG)
    graph_view.pack(fill=tk.BOTH, expand=True)

    # ── Build the control panel (right, top) ─────────────────────────────
    controls = ControlPanel(right_frame, engine, graph_view, logger, bg=_BG)
    controls.pack(fill=tk.X, side=tk.TOP)

    # Wire the graph_view node-selection callback to the control panel
    graph_view._on_node_selected = controls.on_node_selected

    # Pack the logger below the controls
    logger.pack(fill=tk.BOTH, expand=True, side=tk.TOP)

    # ── Seed a few initial nodes for demonstration ───────────────────────
    _seed_initial_nodes(engine, graph_view, controls, logger)

    # ── Start the main loop ──────────────────────────────────────────────
    logger.log("GeoTrack V2 simulator ready", tag="system")
    logger.log(
        f"Environment: {engine.current_environment.name} "
        f"(range factor: {engine.current_environment.signal_factor}, "
        f"success rate: {engine.current_environment.success_rate:.0%})",
        tag="system",
    )

    root.mainloop()


def _seed_initial_nodes(engine, graph_view, controls, logger):
    """Place a handful of starter nodes to demonstrate connectivity."""
    positions = [
        (200, 300),
        (350, 150),
        (400, 400),
        (550, 250),
        (600, 450),
    ]
    for x, y in positions:
        node = engine.add_node(x, y)
        logger.log(f"Node {node.node_id} placed at ({x}, {y})", tag="info")

    controls._refresh_node_dropdowns()
    graph_view.draw()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

if __name__ == "__main__":
    main()
