"""
benchmark.py — Automated benchmark runner for GeoTrack V2.

Generates random topologies and runs both routing algorithms on the same
topology for fair, side-by-side comparison.  All runs are single-threaded
and synchronous — keep node counts and run counts low to avoid UI freeze.
"""

import random
from dataclasses import dataclass, field
from datetime import datetime

from simulator.routing import SimulationEngine, ControlledFlooding, SelectiveFlooding
from simulator.node import LoRaNode
from simulator.environment import ENVIRONMENT_NAMES


# ── Density presets: control how tightly nodes are packed ────────────────

_DENSITY_AREAS = {
    "Sparse": (800, 600, 0, 0),        # full canvas
    "Medium": (560, 420, 120, 90),      # 70% canvas, centred
    "Dense":  (360, 270, 220, 165),     # 45% canvas, centred
}

DENSITY_NAMES = ["Sparse", "Medium", "Dense"]


# ── Result container ────────────────────────────────────────────────────


@dataclass
class BenchmarkResult:
    """Holds the results of a single benchmark run (one environment)."""
    node_count: int
    num_runs: int
    ttl: int
    environment: str
    density: str
    max_forwards: int
    controlled_flooding: dict = field(default_factory=dict)
    selective_flooding: dict = field(default_factory=dict)
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ── Benchmark runner ────────────────────────────────────────────────────


class BenchmarkRunner:
    """
    Automated experiment runner.  Generates a random topology, runs both
    algorithms, and collects metrics for comparison.
    """

    def __init__(
        self,
        node_count=15,
        num_runs=20,
        ttl=5,
        env_name="Open Field",
        density="Medium",
        max_forwards=2,
    ):
        self.node_count = node_count
        self.num_runs = num_runs
        self.ttl = ttl
        self.env_name = env_name
        self.density = density
        self.max_forwards = max_forwards

    # ── Topology generation ──────────────────────────────────────────────

    def _generate_positions(self):
        """Return a list of (x, y) positions for the topology."""
        w, h, ox, oy = _DENSITY_AREAS.get(self.density, _DENSITY_AREAS["Medium"])
        positions = []
        for _ in range(self.node_count):
            x = random.randint(ox + 30, ox + w - 30)
            y = random.randint(oy + 30, oy + h - 30)
            positions.append((x, y))
        return positions

    def _build_engine(self, positions, strategy, env_name=None):
        """Create a SimulationEngine with the given positions and strategy."""
        LoRaNode.reset_counter()
        engine = SimulationEngine(strategy=strategy)
        engine.set_environment(env_name or self.env_name)
        for x, y in positions:
            engine.add_node(x, y)
        return engine

    def _generate_pairs(self, node_ids):
        """Pre-generate random source/destination pairs for fair comparison."""
        pairs = []
        for _ in range(self.num_runs):
            src, dst = random.sample(node_ids, 2)
            pairs.append((src, dst))
        return pairs

    # ── Single-environment run ───────────────────────────────────────────

    def run(self, progress_callback=None):
        """
        Run the benchmark on one environment.

        progress_callback(algorithm_name, run_index, total_runs) is called
        after each transmission so the UI can update a progress label.

        Returns a BenchmarkResult.
        """
        positions = self._generate_positions()

        result = BenchmarkResult(
            node_count=self.node_count,
            num_runs=self.num_runs,
            ttl=self.ttl,
            environment=self.env_name,
            density=self.density,
            max_forwards=self.max_forwards,
        )

        strategies = [
            ("Controlled Flooding", ControlledFlooding()),
            ("Selective Flooding", SelectiveFlooding(max_forwards=self.max_forwards)),
        ]

        # Build one engine to get node IDs, then pre-generate pairs
        temp_engine = self._build_engine(positions, ControlledFlooding())
        node_ids = list(temp_engine.nodes.keys())
        pairs = self._generate_pairs(node_ids)
        del temp_engine

        for algo_name, strategy in strategies:
            engine = self._build_engine(positions, strategy)
            engine.reset_metrics_only()

            for i, (src, dst) in enumerate(pairs):
                engine.send_packet(src, dst, ttl=self.ttl)

                # Clear packet caches between runs to allow same packet IDs
                for node in engine.nodes.values():
                    node.reset()

                if progress_callback:
                    progress_callback(algo_name, i + 1, self.num_runs)

            snapshot = engine.metrics.benchmark_snapshot()

            if algo_name == "Controlled Flooding":
                result.controlled_flooding = snapshot
            else:
                result.selective_flooding = snapshot

        return result

    # ── Multi-environment run (for Chart 3) ──────────────────────────────

    def run_multi_environment(self, progress_callback=None):
        """
        Run the benchmark across all 5 environments on the same topology.
        Returns a list of BenchmarkResult objects — one per environment.
        """
        positions = self._generate_positions()

        # Pre-generate pairs from a temp engine
        temp_engine = self._build_engine(positions, ControlledFlooding())
        node_ids = list(temp_engine.nodes.keys())
        pairs = self._generate_pairs(node_ids)
        del temp_engine

        results = []

        for env_name in ENVIRONMENT_NAMES:
            result = BenchmarkResult(
                node_count=self.node_count,
                num_runs=self.num_runs,
                ttl=self.ttl,
                environment=env_name,
                density=self.density,
                max_forwards=self.max_forwards,
            )

            strategies = [
                ("Controlled Flooding", ControlledFlooding()),
                ("Selective Flooding",
                 SelectiveFlooding(max_forwards=self.max_forwards)),
            ]

            for algo_name, strategy in strategies:
                engine = self._build_engine(positions, strategy, env_name=env_name)
                engine.reset_metrics_only()

                for i, (src, dst) in enumerate(pairs):
                    engine.send_packet(src, dst, ttl=self.ttl)
                    for node in engine.nodes.values():
                        node.reset()

                    if progress_callback:
                        progress_callback(
                            f"{env_name} — {algo_name}",
                            i + 1,
                            self.num_runs,
                        )

                snapshot = engine.metrics.benchmark_snapshot()
                if algo_name == "Controlled Flooding":
                    result.controlled_flooding = snapshot
                else:
                    result.selective_flooding = snapshot

            results.append(result)

        return results
