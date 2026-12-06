import asyncio
import ipaddress
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Tuple

from app.core.exceptions import ErrorCode
from app.schemas.response import DnsResult, HttpHeaderItem
from app.services import http_service
from app.services.security_service import SECURITY_DISCLAIMER, inspect_security_headers
from app.utils.sanitization import sanitize_headers
from app.utils.url_validator import ValidatedURL


def test_sanitize_headers_redacts_sensitive_values() -> None:
    raw = [
        ("Content-Type", "application/json"),
        ("Set-Cookie", "sid=abc123; Secure; HttpOnly"),
        ("Authorization", "Bearer top-secret-token"),
        ("X-API-Key", "live_key_999"),
        ("Strict-Transport-Security", "max-age=31536000"),
    ]
    sanitized = sanitize_headers(raw)
    by_name = {item.name.lower(): item for item in sanitized}

    assert by_name["content-type"].value == "application/json"
    assert by_name["content-type"].redacted is False
    assert by_name["strict-transport-security"].value == "max-age=31536000"
    assert by_name["strict-transport-security"].redacted is False

    for secret_key in ("set-cookie", "authorization", "x-api-key"):
        assert by_name[secret_key].value == "[REDACTED]"
        assert by_name[secret_key].redacted is True


def test_security_headers_all_present() -> None:
    headers = [
        HttpHeaderItem(name="Strict-Transport-Security", value="max-age=31536000; includeSubDomains"),
        HttpHeaderItem(name="Content-Security-Policy", value="default-src 'self'"),
        HttpHeaderItem(name="X-Content-Type-Options", value="nosniff"),
        HttpHeaderItem(name="Referrer-Policy", value="strict-origin-when-cross-origin"),
        HttpHeaderItem(name="Permissions-Policy", value="geolocation=(), camera=()"),
        HttpHeaderItem(name="X-Frame-Options", value="DENY"),
    ]
    result = inspect_security_headers(headers, final_url="https://example.com/")

    assert result.checked is True
    assert result.present_count == 6
    assert result.total_count == 6
    assert result.disclaimer == SECURITY_DISCLAIMER
    assert all(item.present and item.status == "present" for item in result.headers)


def test_security_headers_missing_and_warnings() -> None:
    headers = [
        HttpHeaderItem(name="Strict-Transport-Security", value="max-age=0"),
        HttpHeaderItem(name="Content-Security-Policy", value="default-src 'self' 'unsafe-inline'"),
        HttpHeaderItem(name="X-Content-Type-Options", value="wrong-value"),
    ]
    result = inspect_security_headers(headers, final_url="https://example.com/")

    assert result.checked is True
    assert result.present_count == 3
    by_name = {item.name: item for item in result.headers}

    assert by_name["Strict-Transport-Security"].status == "warning"
    assert by_name["Content-Security-Policy"].status == "warning"
    assert by_name["X-Content-Type-Options"].status == "warning"
    assert by_name["Referrer-Policy"].status == "missing"
    assert by_name["Permissions-Policy"].status == "missing"
    assert by_name["X-Frame-Options"].status == "missing"


def _start_redirect_ssrf_server(redirect_location: str) -> Tuple[ThreadingHTTPServer, int]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            self.send_response(302)
            self.send_header("Location", redirect_location)
            self.send_header("Content-Length", "0")
            self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def test_redirect_to_private_or_metadata_ip_blocked(monkeypatch) -> None:
    # Keep real `ip_validator.validate_ip_address` active for all redirect target checks;
    # only allow hop 0's pinned IP (127.0.0.1) to reach the controlled local test server.
    for target in (
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://localhost/secret",
        "http://10.0.0.1/internal",
    ):
        server, port = _start_redirect_ssrf_server(target)
        monkeypatch.setattr(http_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))

        validated = ValidatedURL(
            original_url=f"http://public.example.test:{port}/start",
            normalized_url=f"http://public.example.test:{port}/start",
            scheme="http",
            hostname="public.example.test",
            port=port,
            path_and_query="/start",
            is_ip_literal=False,
        )

        try:
            result = asyncio.run(
                http_service.inspect_http(
                    validated_url=validated,
                    pinned_ip="127.0.0.1",
                    allowed_ports=[80, 443, port],
                )
            )
        finally:
            server.shutdown()
            server.server_close()

        assert result.status == "failed"
        assert result.redirect_count == 1
        assert result.error_code == ErrorCode.SSRF_BLOCKED.value


def test_redirect_to_domain_resolving_to_private_ip_blocked(monkeypatch) -> None:
    server, port = _start_redirect_ssrf_server("http://rebind.example.test/secret")
    monkeypatch.setattr(http_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))

    async def fake_resolve_dns(hostname: str, port: int = 80, timeout_seconds: float = 5.0):
        return DnsResult(
            hostname=hostname,
            ipv4_addresses=["10.0.0.42"],
            status="success",
            duration_ms=1.0,
        )

    monkeypatch.setattr(http_service, "resolve_dns", fake_resolve_dns)

    validated = ValidatedURL(
        original_url=f"http://public.example.test:{port}/start",
        normalized_url=f"http://public.example.test:{port}/start",
        scheme="http",
        hostname="public.example.test",
        port=port,
        path_and_query="/start",
        is_ip_literal=False,
    )

    try:
        result = asyncio.run(
            http_service.inspect_http(
                validated_url=validated,
                pinned_ip="127.0.0.1",
                allowed_ports=[80, 443, port],
            )
        )
    finally:
        server.shutdown()
        server.server_close()

    assert result.status == "failed"
    assert result.redirect_count == 1
    assert result.error_code == ErrorCode.SSRF_BLOCKED.value


def test_dns_rebinding_protection_does_not_reenable_dns(monkeypatch) -> None:
    """Verify inspect_http connects strictly to pinned_ip without calling socket.getaddrinfo."""
    class OkHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            body = b"pinned"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), OkHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    monkeypatch.setattr(http_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))

    def fail_if_dns_called(*_args, **_kwargs):
        raise AssertionError("socket.getaddrinfo must NOT be called when IP is pinned!")

    monkeypatch.setattr(socket, "getaddrinfo", fail_if_dns_called)

    validated = ValidatedURL(
        original_url=f"http://rebinding-check.example.test:{port}/",
        normalized_url=f"http://rebinding-check.example.test:{port}/",
        scheme="http",
        hostname="rebinding-check.example.test",
        port=port,
        path_and_query="/",
        is_ip_literal=False,
    )

    try:
        result = asyncio.run(
            http_service.inspect_http(
                validated_url=validated,
                pinned_ip="127.0.0.1",
                allowed_ports=[80, 443, port],
            )
        )
    finally:
        server.shutdown()
        server.server_close()

    assert result.status == "success"
    assert result.status_code == 200
    assert result.response_size_bytes == len(b"pinned")
