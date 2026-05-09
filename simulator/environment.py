"""
environment.py — Environment presets for LoRa signal propagation.

Each environment defines a signal factor (multiplied against the base range)
and a per-hop transmission success rate.  These model real-world conditions
without requiring actual RF hardware.
"""


class Environment:
    """Represents a propagation environment with its signal characteristics."""

    def __init__(self, name, signal_factor, success_rate, description):
        self.name = name
        self.signal_factor = signal_factor      # 0.0 – 1.0 multiplier on base range
        self.success_rate = success_rate          # probability that a single hop succeeds
        self.description = description

    def effective_range(self, base_range):
        """Return the maximum communication range in this environment."""
        return base_range * self.signal_factor

    def __repr__(self):
        return (
            f"Environment(name={self.name!r}, "
            f"signal_factor={self.signal_factor}, "
            f"success_rate={self.success_rate})"
        )


# ── Preset Registry ─────────────────────────────────────────────────────────

ENVIRONMENTS = {
    "Line-of-Sight": Environment(
        name="Line-of-Sight",
        signal_factor=1.0,
        success_rate=0.97,
        description="Clear open air, best case",
    ),
    "Open Field": Environment(
        name="Open Field",
        signal_factor=0.85,
        success_rate=0.92,
        description="Flat terrain, some obstacles",
    ),
    "Urban Area": Environment(
        name="Urban Area",
        signal_factor=0.6,
        success_rate=0.75,
        description="Buildings, interference",
    ),
    "Forest": Environment(
        name="Forest",
        signal_factor=0.4,
        success_rate=0.55,
        description="Dense foliage, multipath",
    ),
    "Hills": Environment(
        name="Hills",
        signal_factor=0.3,
        success_rate=0.40,
        description="Terrain obstruction, worst case",
    ),
}

# Default base range in canvas pixels.  Tunable.
BASE_RANGE = 250

# Ordered list of environment names for the UI dropdown.
ENVIRONMENT_NAMES = list(ENVIRONMENTS.keys())
