"""
routing.py — Routing engine and strategy pattern for GeoTrack V2.

Contains:
  - RoutingStrategy (abstract base)
  - ControlledFlooding (default strategy)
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
          - "duplicate"   : packet discarded (already seen)
          - "ttl_expired" : packet dropped (TTL == 0)
          - "delivered"   : packet reached its destination
          - "forwarded"   : packet forwarded to a neighbor
          - "signal_loss" : transmission to a neighbor failed
        """
        ...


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
        events = []

        # 1. Duplicate check
        if current_node.has_seen(packet.packet_id):
            engine.metrics.record_duplicate()
            events.append(("duplicate", {
                "node": current_node.node_id,
                "packet_id": packet.packet_id,
            }))
            return events

        # Mark as seen
        current_node.add_to_cache(packet.packet_id)

        # 2. TTL check
        if packet.ttl <= 0:
            engine.metrics.record_ttl_expiry()
            events.append(("ttl_expired", {
                "node": current_node.node_id,
                "packet_id": packet.packet_id,
            }))
            return events

        # 3. Destination check
        if current_node.node_id == packet.destination_id:
            engine.metrics.record_delivered(packet.hop_count, packet.latency_ms)
            events.append(("delivered", {
                "node": current_node.node_id,
                "packet_id": packet.packet_id,
                "hops": packet.hop_count,
                "latency_ms": packet.latency_ms,
            }))
            return events

        # 4. Forward to all neighbours
        success_rate = engine.current_environment.success_rate

        for neighbor_id in current_node.neighbors:
            # Probabilistic transmission
            if random.random() > success_rate:
                engine.metrics.record_signal_loss()
                events.append(("signal_loss", {
                    "from": current_node.node_id,
                    "to": neighbor_id,
                    "packet_id": packet.packet_id,
                }))
                continue

            # Create a forwarded copy of the packet
            fwd = Packet.__new__(Packet)
            fwd.packet_id = packet.packet_id
            fwd.source_id = packet.source_id
            fwd.destination_id = packet.destination_id
            fwd.ttl = packet.ttl - 1
            fwd.hop_count = packet.hop_count + 1
            fwd.payload = packet.payload
            fwd.timestamp = packet.timestamp
            fwd.path = packet.path + [neighbor_id]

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
