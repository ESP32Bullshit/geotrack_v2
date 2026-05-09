"""
routing.py — Routing engine and strategy pattern for GeoTrack V2.

Contains:
  - RoutingStrategy (abstract base)
  - ControlledFlooding (default strategy)
  - SelectiveFlooding (proposed optimised strategy)
  - SimulationEngine (orchestrator that owns the graph, nodes, and environment)
"""

import math
import random
from abc import ABC, abstractmethod

import networkx as nx

from simulator.environment import ENVIRONMENTS, ENVIRONMENT_NAMES, BASE_RANGE
from simulator.node import LoRaNode
from simulator.packet import Packet
from simulator.metrics import MetricsTracker


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Routing Strategy — abstract interface
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class RoutingStrategy(ABC):
    """Abstract base class for routing algorithms."""

    @abstractmethod
    def route(self, packet, current_node, engine):
        """
        Process *packet* at *current_node* and return a list of
        (event_type, detail_dict) tuples describing what happened.

        Event types:
          - "duplicate"        : packet discarded (already seen)
          - "ttl_expired"      : packet dropped (TTL == 0)
          - "delivered"        : packet reached its destination
          - "forwarded"        : packet forwarded to a neighbor
          - "signal_loss"      : transmission to a neighbor failed
          - "malicious_drop"   : packet silently dropped by malicious node
          - "tampered"         : packet integrity corrupted by malicious node
          - "integrity_failure": packet rejected due to failed integrity check
        """
        ...


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Shared helpers for routing strategies
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _common_checks(packet, current_node, engine):
    """
    Run duplicate / integrity / TTL / destination checks common to all
    strategies.  Returns (events, should_stop).  If should_stop is True
    the caller should return the events immediately.
    """
    events = []

    # 1. Duplicate check
    if current_node.has_seen(packet.packet_id):
        engine.metrics.record_duplicate()
        events.append(("duplicate", {
            "node": current_node.node_id,
            "packet_id": packet.packet_id,
        }))
        return events, True

    # Mark as seen
    current_node.add_to_cache(packet.packet_id)

    # 2. Integrity check — reject tampered packets
    if not packet.integrity_valid:
        engine.metrics.record_integrity_failure()
        events.append(("integrity_failure", {
            "node": current_node.node_id,
            "packet_id": packet.packet_id,
        }))
        return events, True

    # 3. TTL check
    if packet.ttl <= 0:
        engine.metrics.record_ttl_expiry()
        events.append(("ttl_expired", {
            "node": current_node.node_id,
            "packet_id": packet.packet_id,
        }))
        return events, True

    # 4. Destination check
    if current_node.node_id == packet.destination_id:
        engine.metrics.record_delivered(packet.hop_count, packet.latency_ms)
        events.append(("delivered", {
            "node": current_node.node_id,
            "packet_id": packet.packet_id,
            "hops": packet.hop_count,
            "latency_ms": packet.latency_ms,
        }))
        return events, True

    return events, False


def _apply_malicious_behavior(packet, current_node, engine):
    """
    If the current node is malicious, randomly drop or tamper with the
    packet.  Returns (events, should_stop).
    """
    events = []
    if not current_node.is_malicious:
        return events, False

    if random.random() < 0.5:
        # Silent drop
        engine.metrics.record_tampered_drop()
        events.append(("malicious_drop", {
            "node": current_node.node_id,
            "packet_id": packet.packet_id,
        }))
        return events, True
    else:
        # Tamper — corrupt integrity, but keep forwarding
        packet.integrity_valid = False
        packet.payload = "CORRUPTED PAYLOAD — INTEGRITY FAILURE"
        events.append(("tampered", {
            "node": current_node.node_id,
            "packet_id": packet.packet_id,
        }))
        return events, False


def _forward_to_neighbor(packet, current_node, neighbor_id, engine):
    """
    Attempt to forward *packet* from *current_node* to *neighbor_id*.
    Returns list of events (may include recursive sub-events).
    """
    events = []
    success_rate = engine.current_environment.success_rate

    # Probabilistic transmission
    if random.random() > success_rate:
        engine.metrics.record_signal_loss()
        events.append(("signal_loss", {
            "from": current_node.node_id,
            "to": neighbor_id,
            "packet_id": packet.packet_id,
        }))
        return events

    # Create forwarded copy
    fwd = packet.copy(neighbor_id)

    engine.metrics.record_forwarding_op()
    events.append(("forwarded", {
        "from": current_node.node_id,
        "to": neighbor_id,
        "packet_id": packet.packet_id,
        "ttl_remaining": fwd.ttl,
    }))

    # Recursively route at the neighbour
    neighbor_node = engine.nodes[neighbor_id]
    sub_events = engine.strategy.route(fwd, neighbor_node, engine)
    events.extend(sub_events)

    return events


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Controlled Flooding — default strategy
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class ControlledFlooding(RoutingStrategy):
    """
    Controlled flooding: every node that receives a packet forwards it to
    all neighbours, subject to duplicate filtering, TTL limits, and
    probabilistic signal loss.
    """

    def route(self, packet, current_node, engine):
        # Common checks (duplicate, integrity, TTL, destination)
        events, stop = _common_checks(packet, current_node, engine)
        if stop:
            return events

        # Malicious node behavior
        mal_events, mal_stop = _apply_malicious_behavior(
            packet, current_node, engine
        )
        events.extend(mal_events)
        if mal_stop:
            return events

        # Forward to ALL neighbours
        for neighbor_id in current_node.neighbors:
            fwd_events = _forward_to_neighbor(
                packet, current_node, neighbor_id, engine
            )
            events.extend(fwd_events)

        return events


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Selective Flooding — proposed optimised strategy
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


_QUALITY_SCORE = {"strong": 3, "medium": 2, "weak": 1}


class SelectiveFlooding(RoutingStrategy):
    """
    Selective flooding: instead of forwarding to all neighbours, score each
    candidate and forward only to the top-ranked ones.

    Scoring considers:
      - Geographic progress toward the destination
      - Link quality (strong / medium / weak)
      - Local density (fewer neighbours = less redundancy = higher score)

    Neighbours with negative geographic progress are skipped entirely.
    """

    def __init__(self, max_forwards=2):
        self.max_forwards = max_forwards

    def _score_neighbors(self, current_node, packet, engine):
        """
        Return a sorted list of (score, neighbor_id) for all viable
        neighbours.  Neighbours moving away from the destination are
        excluded.
        """
        dst_node = engine.nodes.get(packet.destination_id)
        if dst_node is None:
            return []

        current_dist = math.hypot(
            current_node.x - dst_node.x,
            current_node.y - dst_node.y,
        )

        scored = []
        for nid in current_node.neighbors:
            neighbor = engine.nodes[nid]

            # Geographic progress — distance reduction
            neighbor_dist = math.hypot(
                neighbor.x - dst_node.x,
                neighbor.y - dst_node.y,
            )
            progress = current_dist - neighbor_dist
            if progress <= 0:
                continue  # moving away from destination — skip

            # Normalise progress (0-1 range relative to current distance)
            progress_ratio = progress / current_dist if current_dist > 0 else 0

            # Link quality score
            quality = engine.get_link_quality(current_node.node_id, nid)
            quality_score = _QUALITY_SCORE.get(quality, 1) / 3.0

            # Density penalty — fewer neighbours = higher score
            neighbor_count = len(neighbor.neighbors)
            density_score = 1.0 / max(neighbor_count, 1)

            # Composite score
            score = (
                progress_ratio * 0.5
                + quality_score * 0.3
                + density_score * 0.2
            )
            scored.append((score, nid))

        # Sort descending by score
        scored.sort(reverse=True)
        return scored

    def route(self, packet, current_node, engine):
        # Common checks (duplicate, integrity, TTL, destination)
        events, stop = _common_checks(packet, current_node, engine)
        if stop:
            return events

        # Malicious node behavior
        mal_events, mal_stop = _apply_malicious_behavior(
            packet, current_node, engine
        )
        events.extend(mal_events)
        if mal_stop:
            return events

        # Score neighbours and select top N
        scored = self._score_neighbors(current_node, packet, engine)
        top_neighbors = [nid for _, nid in scored[:self.max_forwards]]

        # If no forward-progress neighbours, fall back to best available
        if not top_neighbors and current_node.neighbors:
            top_neighbors = [current_node.neighbors[0]]

        for neighbor_id in top_neighbors:
            fwd_events = _forward_to_neighbor(
                packet, current_node, neighbor_id, engine
            )
            events.extend(fwd_events)

        return events


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Strategy registry
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STRATEGY_NAMES = ["Controlled Flooding", "Selective Flooding"]

STRATEGIES = {
    "Controlled Flooding": ControlledFlooding,
    "Selective Flooding": SelectiveFlooding,
}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Simulation Engine — owns the graph, nodes, and environment
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SimulationEngine:
    """Central orchestrator for the LoRa mesh simulation."""

    def __init__(self, strategy=None):
        self.graph = nx.Graph()
        self.nodes = {}                        # node_id -> LoRaNode
        self.strategy = strategy or ControlledFlooding()
        self.current_environment = ENVIRONMENTS[ENVIRONMENT_NAMES[0]]
        self.metrics = MetricsTracker()
        self.last_events = []                  # most recent simulation run events
        self.last_packet = None                # most recent packet (for replay)

    # ── Strategy management ──────────────────────────────────────────────

    def set_strategy(self, name, **kwargs):
        """Switch the active routing strategy by name."""
        cls = STRATEGIES.get(name)
        if cls:
            self.strategy = cls(**kwargs)

    def get_strategy_name(self):
        """Return the human-readable name of the active strategy."""
        for name, cls in STRATEGIES.items():
            if isinstance(self.strategy, cls):
                return name
        return "Unknown"

    # ── Node management ──────────────────────────────────────────────────

    def add_node(self, x, y, node_id=None):
        """Create a new LoRa node and place it on the graph."""
        node = LoRaNode(x, y, node_id=node_id)
        self.nodes[node.node_id] = node
        self.graph.add_node(node.node_id, pos=(x, y))
        self._rebuild_edges()
        return node

    def remove_node(self, node_id):
        """Remove a node and all its edges from the simulation."""
        if node_id in self.nodes:
            del self.nodes[node_id]
            self.graph.remove_node(node_id)
            self._rebuild_edges()

    def move_node(self, node_id, x, y):
        """Update a node's position and recompute all edges."""
        if node_id in self.nodes:
            self.nodes[node_id].set_position(x, y)
            self.graph.nodes[node_id]["pos"] = (x, y)
            self._rebuild_edges()

    # ── Environment ──────────────────────────────────────────────────────

    def set_environment(self, env_name):
        """Switch to a different environment preset."""
        self.current_environment = ENVIRONMENTS[env_name]
        self._rebuild_edges()

    # ── Edge computation ─────────────────────────────────────────────────

    def _rebuild_edges(self):
        """Recompute all edges based on current positions and environment."""
        self.graph.remove_edges_from(list(self.graph.edges()))

        effective = self.current_environment.effective_range(BASE_RANGE)
        node_ids = list(self.nodes.keys())

        for i, nid_a in enumerate(node_ids):
            a = self.nodes[nid_a]
            a.neighbors = []
            for nid_b in node_ids[i + 1:]:
                b = self.nodes[nid_b]
                dist = math.hypot(a.x - b.x, a.y - b.y)
                if dist <= effective:
                    self.graph.add_edge(nid_a, nid_b, distance=dist)
                    a.neighbors.append(nid_b)
                    b.neighbors.append(nid_a)

        # Rebuild neighbour lists for nodes whose partners were already processed
        for nid in node_ids:
            self.nodes[nid].neighbors = list(self.graph.neighbors(nid))

    def get_link_quality(self, nid_a, nid_b):
        """
        Return link quality category between two connected nodes.
        Returns: "strong", "medium", or "weak".
        """
        if not self.graph.has_edge(nid_a, nid_b):
            return None
        dist = self.graph.edges[nid_a, nid_b]["distance"]
        effective = self.current_environment.effective_range(BASE_RANGE)
        ratio = dist / effective if effective > 0 else 1.0

        if ratio < 0.4:
            return "strong"
        elif ratio < 0.75:
            return "medium"
        else:
            return "weak"

    # ── Simulation ───────────────────────────────────────────────────────

    def send_packet(self, source_id, destination_id, ttl=5):
        """Create and route a packet from source to destination."""
        if source_id not in self.nodes or destination_id not in self.nodes:
            return []

        packet = Packet(source_id, destination_id, ttl=ttl)
        self.metrics.record_sent()
        self.last_packet = packet

        source_node = self.nodes[source_id]
        events = self.strategy.route(packet, source_node, self)
        self.last_events = events
        return events

    # ── Reset ────────────────────────────────────────────────────────────

    def reset(self):
        """Clear all nodes, edges, and metrics."""
        self.graph.clear()
        self.nodes.clear()
        self.metrics.reset()
        self.last_events = []
        self.last_packet = None
        LoRaNode.reset_counter()

    def reset_metrics_only(self):
        """Keep the topology but clear metrics and packet caches."""
        self.metrics.reset()
        self.last_events = []
        self.last_packet = None
        for node in self.nodes.values():
            node.reset()
