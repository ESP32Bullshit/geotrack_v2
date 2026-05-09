"""
charts.py — Auto-generated matplotlib comparison charts for GeoTrack V2.

Generates three charts after a benchmark run:
  1. Delivery Ratio Comparison (bar chart)
  2. Forwarding Overhead Comparison (bar chart)
  3. Environment vs Delivery Ratio (grouped bar chart)

Charts are displayed in new matplotlib windows and saved as PNGs.
"""

import os
import matplotlib
matplotlib.use("TkAgg")

import matplotlib.pyplot as plt
import numpy as np


# ── Colour palette ──────────────────────────────────────────────────────

_COLOR_CF = "#3498DB"     # blue  — Controlled Flooding
_COLOR_SF = "#27AE60"     # green — Selective Flooding
_BG_COLOR = "#FAFAFA"


def _style_axes(ax, title, ylabel):
    """Apply consistent styling to a chart axes."""
    ax.set_title(title, fontsize=14, fontweight="bold", pad=12, color="#2C3E50")
    ax.set_ylabel(ylabel, fontsize=11, color="#2C3E50")
    ax.tick_params(colors="#2C3E50", labelsize=10)
    ax.set_facecolor(_BG_COLOR)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#BDC3C7")
    ax.spines["bottom"].set_color("#BDC3C7")
    ax.yaxis.grid(True, linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)


def _annotate_bars(ax, bars):
    """Add value labels on top of bars."""
    for bar in bars:
        h = bar.get_height()
        label = f"{h:.1f}" if isinstance(h, float) else str(h)
        ax.annotate(
            label,
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 5),
            textcoords="offset points",
            ha="center", va="bottom",
            fontsize=10, fontweight="bold", color="#2C3E50",
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Chart 1 — Delivery Ratio Comparison
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def generate_delivery_chart(result, output_dir):
    """Bar chart: Controlled Flooding vs Selective Flooding delivery rate."""
    fig, ax = plt.subplots(figsize=(7, 5))
    fig.patch.set_facecolor(_BG_COLOR)

    algorithms = ["Controlled\nFlooding", "Selective\nFlooding"]
    values = [
        result.controlled_flooding.get("Delivery Rate", 0),
        result.selective_flooding.get("Delivery Rate", 0),
    ]
    colors = [_COLOR_CF, _COLOR_SF]

    bars = ax.bar(algorithms, values, color=colors, width=0.5, edgecolor="white",
                  linewidth=1.5, zorder=3)
    _style_axes(ax, "Packet Delivery Ratio Comparison", "Delivery Rate (%)")
    ax.set_ylim(0, 110)
    _annotate_bars(ax, bars)

    # Subtitle with environment info
    ax.text(
        0.5, -0.12,
        f"Environment: {result.environment}  |  Nodes: {result.node_count}  |  "
        f"Runs: {result.num_runs}  |  TTL: {result.ttl}",
        transform=ax.transAxes, ha="center", fontsize=9, color="#7F8C8D",
    )

    fig.tight_layout()
    path = os.path.join(output_dir, "chart_delivery_ratio.png")
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor=_BG_COLOR)
    return fig, path


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Chart 2 — Forwarding Overhead Comparison
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def generate_overhead_chart(result, output_dir):
    """Bar chart: forwarding operations — the headline metric."""
    fig, ax = plt.subplots(figsize=(7, 5))
    fig.patch.set_facecolor(_BG_COLOR)

    algorithms = ["Controlled\nFlooding", "Selective\nFlooding"]
    cf_ops = result.controlled_flooding.get("Forwarding Overhead", 0)
    sf_ops = result.selective_flooding.get("Forwarding Overhead", 0)
    values = [cf_ops, sf_ops]
    colors = [_COLOR_CF, _COLOR_SF]

    bars = ax.bar(algorithms, values, color=colors, width=0.5, edgecolor="white",
                  linewidth=1.5, zorder=3)
    _style_axes(ax, "Forwarding Overhead Comparison", "Forwarding Operations")
    _annotate_bars(ax, bars)

    # Reduction annotation
    if cf_ops > 0:
        reduction = ((cf_ops - sf_ops) / cf_ops) * 100
        ax.text(
            0.5, 0.92,
            f"Selective Flooding reduces overhead by {reduction:.1f}%",
            transform=ax.transAxes, ha="center", fontsize=11,
            fontweight="bold", color="#27AE60",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#E8F8F5",
                      edgecolor="#27AE60", alpha=0.8),
        )

    fig.tight_layout()
    path = os.path.join(output_dir, "chart_forwarding_overhead.png")
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor=_BG_COLOR)
    return fig, path


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Chart 3 — Environment vs Delivery Ratio (grouped)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def generate_environment_chart(results_list, output_dir):
    """
    Grouped bar chart: delivery ratio for both algorithms across all
    environments.  *results_list* is a list of BenchmarkResult objects
    (one per environment).
    """
    fig, ax = plt.subplots(figsize=(10, 6))
    fig.patch.set_facecolor(_BG_COLOR)

    env_names = [r.environment for r in results_list]
    cf_rates = [r.controlled_flooding.get("Delivery Rate", 0) for r in results_list]
    sf_rates = [r.selective_flooding.get("Delivery Rate", 0) for r in results_list]

    x = np.arange(len(env_names))
    width = 0.32

    bars_cf = ax.bar(x - width / 2, cf_rates, width, label="Controlled Flooding",
                     color=_COLOR_CF, edgecolor="white", linewidth=1.5, zorder=3)
    bars_sf = ax.bar(x + width / 2, sf_rates, width, label="Selective Flooding",
                     color=_COLOR_SF, edgecolor="white", linewidth=1.5, zorder=3)

    _style_axes(ax, "Delivery Ratio Across Environments", "Delivery Rate (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(env_names, fontsize=10)
    ax.set_ylim(0, 110)
    ax.legend(fontsize=10, loc="upper right", framealpha=0.9)

    _annotate_bars(ax, bars_cf)
    _annotate_bars(ax, bars_sf)

    fig.tight_layout()
    path = os.path.join(output_dir, "chart_environment_comparison.png")
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor=_BG_COLOR)
    return fig, path


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Convenience wrapper
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def generate_all_charts(single_result, multi_results, output_dir):
    """
    Generate all three charts from benchmark data.

    Parameters:
        single_result  — BenchmarkResult for Charts 1 & 2
        multi_results  — list of BenchmarkResult for Chart 3
        output_dir     — directory to save PNGs

    Returns list of (figure, path) tuples.
    """
    os.makedirs(output_dir, exist_ok=True)
    charts = []
    charts.append(generate_delivery_chart(single_result, output_dir))
    charts.append(generate_overhead_chart(single_result, output_dir))
    charts.append(generate_environment_chart(multi_results, output_dir))
    return charts
