"""
packet.py — Packet data structure for simulated LoRa transmissions.

Each packet carries a unique ID, source/destination node references,
a TTL counter, hop count, an encrypted-payload label, and a creation
timestamp for latency calculation.
"""

import time
import uuid


class Packet:
    """Represents a single LoRa packet traversing the mesh network."""

    def __init__(self, source_id, destination_id, ttl=5):
        self.packet_id = str(uuid.uuid4())[:8]   # short unique ID for readability
        self.source_id = source_id
        self.destination_id = destination_id
        self.ttl = ttl
        self.hop_count = 0
        self.payload = "AES-128 / ECIES ENCRYPTED"
        self.timestamp = time.time()
        self.path = [source_id]                    # ordered list of visited node IDs
        self.integrity_valid = True                # False when tampered by malicious node

    # ── Forwarding helpers ───────────────────────────────────────────────

    def copy(self, next_node_id):
        """Create a forwarded copy with decremented TTL and incremented hops."""
        fwd = Packet.__new__(Packet)
        fwd.packet_id = self.packet_id
        fwd.source_id = self.source_id
        fwd.destination_id = self.destination_id
        fwd.ttl = self.ttl - 1
        fwd.hop_count = self.hop_count + 1
        fwd.payload = self.payload
        fwd.timestamp = self.timestamp
        fwd.path = self.path + [next_node_id]
        fwd.integrity_valid = self.integrity_valid
        return fwd

    def decrement_ttl(self):
        """Decrement TTL and increment hop count.  Returns the new TTL."""
        self.ttl -= 1
        self.hop_count += 1
        return self.ttl

    def record_hop(self, node_id):
        """Append a node to the traversal path."""
        self.path.append(node_id)

    # ── Latency ──────────────────────────────────────────────────────────

    @property
    def latency_ms(self):
        """Simulated latency based on hop count (15 ms per hop)."""
        return self.hop_count * 15.0

    # ── Display ──────────────────────────────────────────────────────────

    def __repr__(self):
        return (
            f"Packet(id={self.packet_id}, "
            f"src={self.source_id}, dst={self.destination_id}, "
            f"ttl={self.ttl}, hops={self.hop_count})"
        )
