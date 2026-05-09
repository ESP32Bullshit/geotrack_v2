"""
node.py — LoRa node representation for the mesh network simulator.

Each node simulates a physical LoRa module (e.g. ESP32 + LoRa).  It carries
identity attributes, canvas coordinates, a dynamically-computed neighbor list,
and a packet cache for duplicate filtering.
"""


class LoRaNode:
    """A single LoRa module in the simulated mesh network."""

    # Class-level counter for generating sequential node IDs.
    _next_id = 1

    def __init__(self, x, y, node_id=None):
        if node_id is None:
            node_id = f"N{LoRaNode._next_id}"
            LoRaNode._next_id += 1

        self.node_id = node_id
        self.device_label = f"LoRa Module #{node_id[1:]}"
        self.x = x
        self.y = y
        self.neighbors = []                 # list of neighbor node IDs
        self.received_packets = set()       # set of packet IDs already processed
        self.is_malicious = False            # reserved for optional enhancement

    def toggle_malicious(self):
        """Toggle this node's malicious status."""
        self.is_malicious = not self.is_malicious
        return self.is_malicious

    # ── Duplicate filtering ──────────────────────────────────────────────

    def has_seen(self, packet_id):
        """Return True if this node has already processed the given packet."""
        return packet_id in self.received_packets

    def add_to_cache(self, packet_id):
        """Record a packet ID as seen so future duplicates are discarded."""
        self.received_packets.add(packet_id)

    # ── State management ─────────────────────────────────────────────────

    def reset(self):
        """Clear the received-packet cache (called on simulation reset)."""
        self.received_packets.clear()

    # ── Geometry ─────────────────────────────────────────────────────────

    @property
    def position(self):
        return (self.x, self.y)

    def set_position(self, x, y):
        self.x = x
        self.y = y

    # ── Display ──────────────────────────────────────────────────────────

    def __repr__(self):
        return f"LoRaNode(id={self.node_id}, pos=({self.x:.0f}, {self.y:.0f}))"

    @classmethod
    def reset_counter(cls):
        """Reset the auto-increment counter (useful for full simulation reset)."""
        cls._next_id = 1
