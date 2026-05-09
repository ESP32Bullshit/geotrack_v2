"""
logger.py — Scrollable, color-coded log panel for GeoTrack V2.

Displays timestamped simulation events (forwarding, delivery, drops,
duplicates) in a scrollable Text widget with color-coded tags.
"""

import tkinter as tk
from datetime import datetime


# Tag names and their foreground colours.
_TAG_COLORS = {
    "info":      "#5D6D7E",   # grey  — general info / forwarding
    "delivered": "#27AE60",   # green — successful delivery
    "drop":      "#E74C3C",   # red   — signal loss / TTL expiry
    "duplicate": "#E67E22",   # amber — duplicate discards
    "system":    "#2980B9",   # blue  — system messages
    "security":  "#8B0000",   # dark red — malicious / integrity events
}


class LogPanel(tk.Frame):
    """Scrollable text-based log panel with colour-coded entries."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)

        # ── Header bar ───────────────────────────────────────────────────
        header = tk.Frame(self, bg="#F0F2F5")
        header.pack(fill=tk.X)

        tk.Label(
            header,
            text="Event Log",
            font=("Consolas", 11, "bold"),
            bg="#F0F2F5",
            fg="#2C3E50",
        ).pack(side=tk.LEFT, padx=8, pady=4)

        tk.Button(
            header,
            text="Clear",
            font=("Consolas", 9),
            bg="#ECF0F1",
            fg="#2C3E50",
            activebackground="#D5DBDB",
            activeforeground="#2C3E50",
            bd=0,
            padx=8,
            pady=2,
            command=self._clear,
        ).pack(side=tk.RIGHT, padx=8, pady=4)

        # ── Text area + scrollbar ────────────────────────────────────────
        text_frame = tk.Frame(self, bg="#F0F2F5")
        text_frame.pack(fill=tk.BOTH, expand=True)

        self._scrollbar = tk.Scrollbar(text_frame, orient=tk.VERTICAL)
        self._scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._text = tk.Text(
            text_frame,
            wrap=tk.WORD,
            font=("Consolas", 9),
            bg="#FFFFFF",
            fg="#2C3E50",
            insertbackground="#2C3E50",
            selectbackground="#D5E8F0",
            bd=0,
            padx=6,
            pady=4,
            state=tk.DISABLED,
            yscrollcommand=self._scrollbar.set,
        )
        self._text.pack(fill=tk.BOTH, expand=True)
        self._scrollbar.config(command=self._text.yview)

        # Register colour tags
        for tag, color in _TAG_COLORS.items():
            self._text.tag_configure(tag, foreground=color)

    # ── Public API ───────────────────────────────────────────────────────

    def log(self, message, tag="info"):
        """Append a timestamped, colour-coded message to the log."""
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        line = f"[{timestamp}]  {message}\n"

        self._text.configure(state=tk.NORMAL)
        self._text.insert(tk.END, line, tag)
        self._text.configure(state=tk.DISABLED)
        self._text.see(tk.END)

    def log_events(self, events):
        """Process a list of routing events and log each one."""
        for etype, detail in events:
            if etype == "forwarded":
                self.log(
                    f"Packet {detail['packet_id']} forwarded: "
                    f"{detail['from']} -> {detail['to']}  "
                    f"(TTL remaining: {detail['ttl_remaining']})",
                    tag="info",
                )
            elif etype == "delivered":
                self.log(
                    f"Packet {detail['packet_id']} DELIVERED at {detail['node']}  "
                    f"(Hops: {detail['hops']}, Latency: {detail['latency_ms']:.1f} ms)",
                    tag="delivered",
                )
            elif etype == "signal_loss":
                self.log(
                    f"Packet {detail['packet_id']} DROPPED - "
                    f"weak link failure {detail['from']} -> {detail['to']}",
                    tag="drop",
                )
            elif etype == "ttl_expired":
                self.log(
                    f"Packet {detail['packet_id']} DROPPED - "
                    f"TTL expired at {detail['node']}",
                    tag="drop",
                )
            elif etype == "duplicate":
                self.log(
                    f"Packet {detail['packet_id']} discarded - "
                    f"duplicate at {detail['node']}",
                    tag="duplicate",
                )
            elif etype == "malicious_drop":
                self.log(
                    f"⚠ Packet {detail['packet_id']} DROPPED - "
                    f"malicious node {detail['node']} silently dropped packet",
                    tag="security",
                )
            elif etype == "tampered":
                self.log(
                    f"⚠ Packet {detail['packet_id']} TAMPERED - "
                    f"malicious node {detail['node']} corrupted payload integrity",
                    tag="security",
                )
            elif etype == "integrity_failure":
                self.log(
                    f"🛡 Packet {detail['packet_id']} REJECTED - "
                    f"integrity check failed at {detail['node']}",
                    tag="security",
                )

    # ── Internal ─────────────────────────────────────────────────────────

    def _clear(self):
        self._text.configure(state=tk.NORMAL)
        self._text.delete("1.0", tk.END)
        self._text.configure(state=tk.DISABLED)
