import asyncio
import ipaddress
import socket
import threading

from app.core.exceptions import ErrorCode
from app.services import tcp_service


def test_tcp_rejects_loopback_ip_by_default() -> None:
    result = asyncio.run(tcp_service.check_tcp_connection("127.0.0.1", 80, timeout_seconds=1.0))
    assert result.status == "failed"
    assert result.error_code == ErrorCode.SSRF_BLOCKED.value
    assert result.duration_ms is None


def test_tcp_connection_success(monkeypatch) -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def accept_once() -> None:
        try:
            conn, _ = server.accept()
            conn.close()
        except OSError:
            pass

    thread = threading.Thread(target=accept_once, daemon=True)
    thread.start()

    monkeypatch.setattr(
        tcp_service,
        "validate_ip_address",
        lambda ip: ipaddress.ip_address(ip),
    )

    try:
        result = asyncio.run(tcp_service.check_tcp_connection("127.0.0.1", port, timeout_seconds=2.0))
    finally:
        server.close()
        thread.join(timeout=1.0)

    assert result.status == "success"
    assert result.target_ip == "127.0.0.1"
    assert result.port == port
    assert result.duration_ms is not None and result.duration_ms >= 0.0
    assert result.error_code is None


def test_tcp_connection_refused(monkeypatch) -> None:
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.bind(("127.0.0.1", 0))
    closed_port = probe.getsockname()[1]
    probe.close()

    monkeypatch.setattr(
        tcp_service,
        "validate_ip_address",
        lambda ip: ipaddress.ip_address(ip),
    )

    result = asyncio.run(
        tcp_service.check_tcp_connection("127.0.0.1", closed_port, timeout_seconds=5.0)
    )
    assert result.status == "failed"
    assert result.error_code == ErrorCode.TCP_CONNECTION_FAILED.value
    assert result.duration_ms is None


def test_tcp_connection_timeout(monkeypatch) -> None:
    monkeypatch.setattr(
        tcp_service,
        "validate_ip_address",
        lambda ip: ipaddress.ip_address(ip),
    )

    def fake_create_connection(_addr, timeout=None):
        raise socket.timeout("timed out")

    monkeypatch.setattr(socket, "create_connection", fake_create_connection)

    result = asyncio.run(tcp_service.check_tcp_connection("93.184.216.34", 443, timeout_seconds=0.1))
    assert result.status == "failed"
    assert result.error_code == ErrorCode.TCP_TIMEOUT.value
    assert result.duration_ms is None
