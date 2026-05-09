"""
metrics.py — Session-wide metrics tracker for the GeoTrack V2 simulator.

Tracks delivery statistics, hop counts, latency, and drop reasons.
All metrics reset when the simulation is reset.
"""


class MetricsTracker:
    """Accumulates and exposes network performance metrics."""

    def __init__(self):
        self.reset()

    # ── Recording ────────────────────────────────────────────────────────

    def record_sent(self):
        self.packets_sent += 1

    def record_delivered(self, hop_count, latency_ms):
        self.packets_delivered += 1
        self._hop_counts.append(hop_count)
        self._latencies.append(latency_ms)

    def record_signal_loss(self):
        self.signal_loss_drops += 1

    def record_ttl_expiry(self):
        self.ttl_expiry_drops += 1

    def record_duplicate(self):
        self.duplicate_discards += 1

    def record_forwarding_op(self):
        """Record a single forwarding operation (used for overhead & energy)."""
        self.forwarding_ops += 1

    def record_integrity_failure(self):
        """Record detection of a tampered packet."""
        self.integrity_failures += 1

    def record_tampered_drop(self):
        """Record a packet dropped due to malicious tampering."""
        self.tampered_drops += 1

    # ── Computed properties ──────────────────────────────────────────────

    @property
    def delivery_rate(self):
        """Delivery rate as a percentage (0–100)."""
        if self.packets_sent == 0:
            return 0.0
        return (self.packets_delivered / self.packets_sent) * 100.0

    @property
    def average_hop_count(self):
        if not self._hop_counts:
            return 0.0
        return sum(self._hop_counts) / len(self._hop_counts)

    @property
    def average_latency(self):
        """Average latency in milliseconds."""
        if not self._latencies:
            return 0.0
        return sum(self._latencies) / len(self._latencies)

    @property
    def estimated_energy(self):
        """Estimated energy usage (1 unit per forwarding operation)."""
        return self.forwarding_ops

    # ── Reset ────────────────────────────────────────────────────────────

    def reset(self):
        self.packets_sent = 0
        self.packets_delivered = 0
        self.signal_loss_drops = 0
        self.ttl_expiry_drops = 0
        self.duplicate_discards = 0
        self.forwarding_ops = 0
        self.integrity_failures = 0
        self.tampered_drops = 0
        self._hop_counts = []
        self._latencies = []

    # ── Snapshot for UI ──────────────────────────────────────────────────

    def snapshot(self):
        """Return a dict of all display-ready metrics."""
        return {
            "Packets Sent": self.packets_sent,
            "Packets Delivered": self.packets_delivered,
            "Delivery Rate": f"{self.delivery_rate:.1f}%",
            "Avg Hop Count": f"{self.average_hop_count:.2f}",
            "Signal Loss Drops": self.signal_loss_drops,
            "TTL Expiry Drops": self.ttl_expiry_drops,
            "Duplicate Discards": self.duplicate_discards,
            "Avg Latency": f"{self.average_latency:.1f} ms",
            "Forwarding Ops": self.forwarding_ops,
            "Estimated Energy": self.estimated_energy,
            "Integrity Failures": self.integrity_failures,
            "Tampered Drops": self.tampered_drops,
        }

    def benchmark_snapshot(self):
        """Return a dict of raw numeric metrics for benchmark comparison."""
        return {
            "Packets Sent": self.packets_sent,
            "Packets Delivered": self.packets_delivered,
            "Delivery Rate": round(self.delivery_rate, 2),
            "Avg Hop Count": round(self.average_hop_count, 2),
            "Forwarding Overhead": self.forwarding_ops,
            "Duplicate Packets": self.duplicate_discards,
            "Packets Dropped": self.signal_loss_drops + self.ttl_expiry_drops,
            "Estimated Energy": self.estimated_energy,
            "Integrity Failures": self.integrity_failures,
            "Tampered Drops": self.tampered_drops,
            "Avg Latency": round(self.average_latency, 2),
        }
