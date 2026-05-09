"""
graph_view.py — Interactive matplotlib canvas for the LoRa mesh network.

Handles:
  - Node rendering (colour-coded by state, including malicious nodes)
  - Edge rendering (colour-coded by link quality)
  - Node dragging with live edge recalculation
  - Hop-by-hop packet animation
  - Right-click context menu for toggling malicious status
"""

import math
import tkinter as tk

import matplotlib
matplotlib.use("TkAgg")

import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import FancyArrowPatch
import matplotlib.animation as animation

from simulator.environment import BASE_RANGE


# ── Colour constants ────────────────────────────────────────────────────

_NODE_COLORS = {
    "default":     "#4A90D9",   # vivid blue
    "source":      "#2ECC71",   # green
    "destination": "#E74C3C",   # red
    "forwarding":  "#F39C12",   # amber
    "malicious":   "#8B0000",   # dark red
}

_LINK_COLORS = {
    "strong": "#27AE60",        # green
    "medium": "#E67E22",        # orange
    "weak":   "#E74C3C",        # red
}

_CANVAS_BG     = "#FFFFFF"
_NODE_BORDER   = "#2C3E50"
_LABEL_COLOR   = "#2C3E50"
_RANGE_CIRCLE  = "#95A5A6"


class GraphView(tk.Frame):
    """Matplotlib-based interactive canvas for the mesh network."""

    def __init__(self, parent, engine, logger=None, on_node_selected=None, **kwargs):
        super().__init__(parent, **kwargs)
        self.engine = engine
        self.logger = logger
        self._on_node_selected = on_node_selected

        # Interaction state
        self._dragging_node = None
        self._selected_node = None
        self._source_id = None
        self._destination_id = None

        # Animation state
        self._anim = None
        self._animating = False
        self._anim_events = []
        self._anim_idx = 0

        # ── Figure setup ─────────────────────────────────────────────────
        self._fig, self._ax = plt.subplots(figsize=(8, 6), dpi=100)
        self._fig.patch.set_facecolor(_CANVAS_BG)
        self._ax.set_facecolor(_CANVAS_BG)
        self._ax.set_xlim(0, 800)
        self._ax.set_ylim(0, 600)
        self._ax.set_aspect("equal")
        self._ax.axis("off")

        self._canvas = FigureCanvasTkAgg(self._fig, master=self)
        self._canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # ── Event bindings ───────────────────────────────────────────────
        self._canvas.mpl_connect("button_press_event", self._on_press)
        self._canvas.mpl_connect("motion_notify_event", self._on_motion)
        self._canvas.mpl_connect("button_release_event", self._on_release)

        # ── Right-click context menu ─────────────────────────────────────
        self._context_menu = tk.Menu(self, tearoff=0,
                                     bg="#FFFFFF", fg="#2C3E50",
                                     font=("Consolas", 10))
        self._context_menu.add_command(
            label="Toggle Malicious",
            command=self._toggle_malicious,
        )
        self._context_node = None  # node ID under right-click

        self.draw()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Drawing
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def draw(self, highlight_nodes=None, highlight_edges=None,
             tampered_edges=None):
        """Redraw the entire graph on the canvas."""
        if highlight_nodes is None:
            highlight_nodes = set()
        if highlight_edges is None:
            highlight_edges = set()
        if tampered_edges is None:
            tampered_edges = set()

        self._ax.clear()
        self._ax.set_facecolor(_CANVAS_BG)
        self._ax.set_xlim(0, 800)
        self._ax.set_ylim(0, 600)
        self._ax.set_aspect("equal")
        self._ax.axis("off")

        engine = self.engine

        # ── Draw effective range circle for selected node ────────────────
        if self._selected_node and self._selected_node in engine.nodes:
            node = engine.nodes[self._selected_node]
            eff = engine.current_environment.effective_range(BASE_RANGE)
            circle = plt.Circle(
                (node.x, node.y), eff,
                fill=False,
                edgecolor=_RANGE_CIRCLE,
                linewidth=1,
                linestyle="--",
                alpha=0.4,
            )
            self._ax.add_patch(circle)

        # ── Draw edges ───────────────────────────────────────────────────
        for nid_a, nid_b in engine.graph.edges():
            a = engine.nodes[nid_a]
            b = engine.nodes[nid_b]
            quality = engine.get_link_quality(nid_a, nid_b)
            color = _LINK_COLORS.get(quality, _LINK_COLORS["weak"])

            edge_key = (nid_a, nid_b)
            edge_key_rev = (nid_b, nid_a)
            lw = 1.2
            alpha = 0.5

            # Tampered edge — brief red highlight
            if edge_key in tampered_edges or edge_key_rev in tampered_edges:
                color = "#8B0000"
                lw = 3.0
                alpha = 1.0
            elif edge_key in highlight_edges or edge_key_rev in highlight_edges:
                color = "#E0AF68"
                lw = 2.8
                alpha = 1.0

            self._ax.plot(
                [a.x, b.x], [a.y, b.y],
                color=color,
                linewidth=lw,
                alpha=alpha,
                zorder=1,
            )

        # ── Draw nodes ───────────────────────────────────────────────────
        for nid, node in engine.nodes.items():
            # Determine colour
            if node.is_malicious:
                color = _NODE_COLORS["malicious"]
            elif nid in highlight_nodes:
                color = _NODE_COLORS["forwarding"]
            elif nid == self._source_id:
                color = _NODE_COLORS["source"]
            elif nid == self._destination_id:
                color = _NODE_COLORS["destination"]
            else:
                color = _NODE_COLORS["default"]

            # Node circle
            border = "#FF0000" if node.is_malicious else _NODE_BORDER
            circle = plt.Circle(
                (node.x, node.y), 14,
                facecolor=color,
                edgecolor=border,
                linewidth=2.0 if node.is_malicious else 1.5,
                zorder=3,
            )
            self._ax.add_patch(circle)

            # Label
            self._ax.text(
                node.x, node.y, nid,
                ha="center", va="center",
                fontsize=8, fontweight="bold",
                color="#FFFFFF",
                zorder=4,
            )

            # Malicious warning indicator
            if node.is_malicious:
                self._ax.text(
                    node.x, node.y + 20, "⚠",
                    ha="center", va="center",
                    fontsize=10,
                    color="#FF0000",
                    zorder=5,
                )

        # ── Title / environment indicator ────────────────────────────────
        algo_name = engine.get_strategy_name()
        self._ax.text(
            10, 590,
            f"Environment: {engine.current_environment.name}  |  "
            f"Algorithm: {algo_name}",
            fontsize=9,
            color="#7F8C8D",
            zorder=5,
        )

        node_count = len(engine.nodes)
        edge_count = engine.graph.number_of_edges()
        self._ax.text(
            10, 575,
            f"Nodes: {node_count}   Links: {edge_count}",
            fontsize=8,
            color="#7F8C8D",
            zorder=5,
        )

        self._canvas.draw_idle()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Source / Destination highlighting
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def set_source(self, node_id):
        self._source_id = node_id
        self.draw()

    def set_destination(self, node_id):
        self._destination_id = node_id
        self.draw()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Mouse interaction — drag & click-to-place
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _hit_test(self, x, y, radius=18):
        """Return the node_id under (x, y), or None."""
        for nid, node in self.engine.nodes.items():
            if math.hypot(node.x - x, node.y - y) <= radius:
                return nid
        return None

    def _on_press(self, event):
        if event.inaxes != self._ax or event.xdata is None:
            return

        # Right-click — show context menu
        if event.button == 3:
            hit = self._hit_test(event.xdata, event.ydata)
            if hit:
                self._context_node = hit
                # Convert matplotlib coords to tkinter screen coords
                tk_widget = self._canvas.get_tk_widget()
                # Get the pixel position from the matplotlib event
                x_px = int(event.x)
                y_px = int(tk_widget.winfo_height() - event.y)
                screen_x = tk_widget.winfo_rootx() + x_px
                screen_y = tk_widget.winfo_rooty() + y_px
                self._context_menu.tk_popup(screen_x, screen_y)
            return

        hit = self._hit_test(event.xdata, event.ydata)
        if hit:
            self._dragging_node = hit
            self._selected_node = hit
            if self._on_node_selected:
                self._on_node_selected(hit)
            self.draw()
        else:
            # Click on empty space — deselect
            self._selected_node = None
            self.draw()

    def _on_motion(self, event):
        if self._dragging_node is None or event.inaxes != self._ax:
            return
        if event.xdata is None or event.ydata is None:
            return

        # Clamp to canvas bounds
        x = max(20, min(780, event.xdata))
        y = max(20, min(580, event.ydata))

        self.engine.move_node(self._dragging_node, x, y)
        self.draw()

    def _on_release(self, event):
        if self._dragging_node is not None:
            self._dragging_node = None
            self.draw()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Context menu — toggle malicious
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _toggle_malicious(self):
        """Toggle malicious status on the right-clicked node."""
        nid = self._context_node
        if nid and nid in self.engine.nodes:
            node = self.engine.nodes[nid]
            is_mal = node.toggle_malicious()
            status = "MALICIOUS" if is_mal else "normal"
            if self.logger:
                self.logger.log(
                    f"Node {nid} set to {status}", tag="system"
                )
            self.draw()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Packet animation
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def animate_events(self, events, callback=None):
        """
        Animate routing events hop-by-hop on the canvas.
        Each forwarded/delivered event highlights the relevant edge and nodes.
        Calls *callback* when animation is complete.
        """
        # Collect animation steps
        steps = []
        for etype, detail in events:
            if etype == "forwarded":
                steps.append((detail["from"], detail["to"], "forward"))
            elif etype == "delivered":
                steps.append((None, detail["node"], "deliver"))
            elif etype == "tampered":
                steps.append((None, detail["node"], "tamper"))
            elif etype == "integrity_failure":
                steps.append((None, detail["node"], "integrity"))

        if not steps:
            self.draw()
            if callback:
                callback()
            return

        self._anim_steps = steps
        self._anim_step_idx = 0
        self._anim_callback = callback
        self._anim_highlight_nodes = set()
        self._anim_highlight_edges = set()
        self._anim_tampered_edges = set()

        # Start the animation timer
        self._run_next_anim_step()

    def _run_next_anim_step(self):
        """Execute one animation step and schedule the next."""
        if self._anim_step_idx >= len(self._anim_steps):
            # Animation complete — final redraw and callback
            self.after(600, self._finish_animation)
            return

        step = self._anim_steps[self._anim_step_idx]
        from_node, to_node, step_type = step

        if step_type == "deliver":
            self._anim_highlight_nodes.add(to_node)
        elif step_type == "tamper":
            self._anim_highlight_nodes.add(to_node)
        elif step_type == "integrity":
            self._anim_highlight_nodes.add(to_node)
        elif step_type == "forward":
            self._anim_highlight_nodes.add(from_node)
            self._anim_highlight_nodes.add(to_node)
            self._anim_highlight_edges.add((from_node, to_node))

        self.draw(
            highlight_nodes=self._anim_highlight_nodes,
            highlight_edges=self._anim_highlight_edges,
            tampered_edges=self._anim_tampered_edges,
        )

        self._anim_step_idx += 1
        # Schedule next step with delay for visual effect
        self.after(350, self._run_next_anim_step)

    def _finish_animation(self):
        """Clean up after animation completes."""
        self._anim_highlight_nodes = set()
        self._anim_highlight_edges = set()
        self._anim_tampered_edges = set()
        self.draw()
        if self._anim_callback:
            self._anim_callback()
