"""Monotonic timing measurement utilities for independent network stages."""

import time
from dataclasses import dataclass
from typing import Optional

from app.schemas.response import (
    DnsResult,
    HttpResult,
    TcpResult,
    TimingResult,
    TimingStage,
    TlsResult,
)

TIMING_METHODOLOGY = (
    "Each diagnostic stage is executed and timed independently on the backend server using a "
    "high-resolution monotonic clock (time.perf_counter). DNS, TCP, TLS, and HTTP durations "
    "are never derived by subtracting one stage from another. Total investigation duration "
    "measures the end-to-end orchestration wall time, which may exceed the sum of individual "
    "stage bars because HTTP performs its own request/redirect connection lifecycle."
)


def elapsed_ms(start: float, end: float) -> float:
    """Compute elapsed milliseconds from two `time.perf_counter()` readings."""
    return round(max(0.0, (end - start) * 1000.0), 2)


@dataclass
class MonotonicTimer:
    """Context manager measuring elapsed wall-clock milliseconds via monotonic clock."""

    start_time: float = 0.0
    end_time: float = 0.0
    duration_ms: Optional[float] = None

    def __enter__(self) -> "MonotonicTimer":
        self.start_time = time.perf_counter()
        self.end_time = self.start_time
        self.duration_ms = None
        return self

    def __exit__(self, _exc_type: object, _exc: object, _tb: object) -> None:
        self.end_time = time.perf_counter()
        self.duration_ms = elapsed_ms(self.start_time, self.end_time)


def build_timing_result(
    dns: DnsResult,
    tcp: TcpResult,
    tls: TlsResult,
    http: HttpResult,
    total_ms: float,
) -> TimingResult:
    """Construct a structured TimingResult strictly from collected stage durations."""
    stages = [
        TimingStage(
            stage="dns",
            label="DNS Lookup",
            duration_ms=dns.duration_ms,
            status=dns.status,
            included_scope="Measures socket.getaddrinfo hostname resolution only.",
            unavailable_reason=(
                None if dns.duration_ms is not None else (dns.error_message or "DNS timing unavailable.")
            ),
        ),
        TimingStage(
            stage="tcp",
            label="TCP Connection",
            duration_ms=tcp.duration_ms,
            status=tcp.status,
            included_scope="Measures TCP 3-way handshake directly to the validated IP and port.",
            unavailable_reason=(
                None if tcp.duration_ms is not None else (tcp.error_message or "TCP timing unavailable.")
            ),
        ),
        TimingStage(
            stage="tls",
            label="TLS Handshake",
            duration_ms=tls.duration_ms,
            status=tls.status,
            included_scope="Measures ssl.do_handshake() with certificate verification, excluding TCP connect.",
            unavailable_reason=(
                None if tls.duration_ms is not None else (tls.error_message or "TLS timing unavailable.")
            ),
        ),
        TimingStage(
            stage="http",
            label="HTTP Request",
            duration_ms=http.duration_ms,
            status=http.status,
            included_scope=(
                "Measures full HTTP GET execution (including validated redirects and bounded body read)."
            ),
            unavailable_reason=(
                None if http.duration_ms is not None else (http.error_message or "HTTP timing unavailable.")
            ),
        ),
    ]

    return TimingResult(
        dns_ms=dns.duration_ms,
        tcp_ms=tcp.duration_ms,
        tls_ms=tls.duration_ms,
        http_ms=http.duration_ms,
        total_ms=total_ms,
        stages=stages,
        methodology=TIMING_METHODOLOGY,
    )
