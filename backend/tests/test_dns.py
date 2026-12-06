import asyncio
import socket
import time

from app.core.exceptions import ErrorCode
from app.services.dns_service import resolve_dns


def test_dns_resolution_success_ipv4_and_ipv6(monkeypatch) -> None:
    def fake_getaddrinfo(host, port, family=0, type=0):
        assert host == "example.com"
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
            (
                socket.AF_INET6,
                socket.SOCK_STREAM,
                6,
                "",
                ("2606:2800:220:1:248:1893:25c8:1946", port, 0, 0),
            ),
        ]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    result = asyncio.run(resolve_dns("example.com", port=443, timeout_seconds=2.0))

    assert result.status == "success"
    assert result.hostname == "example.com"
    assert result.ipv4_addresses == ["93.184.216.34"]
    assert result.ipv6_addresses == ["2606:2800:220:1:248:1893:25c8:1946"]
    assert result.duration_ms is not None and result.duration_ms >= 0.0
    assert result.error_code is None


def test_dns_resolution_failure(monkeypatch) -> None:
    def fake_getaddrinfo(_host, _port, family=0, type=0):
        raise socket.gaierror(11001, "getaddrinfo failed")

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    result = asyncio.run(resolve_dns("nonexistent.invalid", port=443, timeout_seconds=2.0))

    assert result.status == "failed"
    assert result.error_code == ErrorCode.DNS_RESOLUTION_FAILED.value
    assert result.duration_ms is None
    assert result.ipv4_addresses == []
    assert result.ipv6_addresses == []


def test_dns_resolution_timeout(monkeypatch) -> None:
    def slow_getaddrinfo(_host, _port, family=0, type=0):
        time.sleep(0.3)
        return []

    monkeypatch.setattr(socket, "getaddrinfo", slow_getaddrinfo)
    result = asyncio.run(resolve_dns("slow.example.com", port=443, timeout_seconds=0.05))

    assert result.status == "failed"
    assert result.error_code == ErrorCode.DNS_RESOLUTION_FAILED.value
    assert "timed out" in (result.error_message or "").lower()
    assert result.duration_ms is None


def test_dns_skips_ip_literal() -> None:
    result = asyncio.run(resolve_dns("1.1.1.1", port=443, timeout_seconds=2.0))
    assert result.status == "skipped"
    assert result.ipv4_addresses == ["1.1.1.1"]
    assert result.duration_ms is None
