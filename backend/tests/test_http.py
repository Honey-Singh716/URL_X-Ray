import asyncio
import ipaddress
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Tuple

from app.core.exceptions import ErrorCode
from app.services import http_service
from app.utils import ip_validator
from app.utils.url_validator import ValidatedURL


def _start_test_http_server() -> Tuple[ThreadingHTTPServer, int]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            if self.path == "/ok":
                body = b"Hello URL X-RAY"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Observed-Host", self.headers.get("Host", ""))
                self.send_header("Set-Cookie", "session=supersecret123; HttpOnly")
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", "/ok")
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif self.path == "/loop":
                self.send_response(302)
                self.send_header("Location", "/loop")
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif self.path == "/not-found":
                body = b"missing"
                self.send_response(404)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/large-declared":
                body = b"x" * 2048
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/large-stream":
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.end_headers()
                self.wfile.write(b"a" * 2048)
            elif self.path == "/slow":
                time.sleep(0.5)
                body = b"late"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(400)
                self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def _allow_local_ip_in_http_tests(monkeypatch) -> None:
    monkeypatch.setattr(http_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))
    monkeypatch.setattr(ip_validator, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))


def test_http_successful_response_with_pinned_ip_and_redaction(monkeypatch) -> None:
    server, port = _start_test_http_server()
    _allow_local_ip_in_http_tests(monkeypatch)

    validated = ValidatedURL(
        original_url=f"http://app.example.test:{port}/ok",
        normalized_url=f"http://app.example.test:{port}/ok",
        scheme="http",
        hostname="app.example.test",
        port=port,
        path_and_query="/ok",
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
    assert result.response_size_bytes == len(b"Hello URL X-RAY")
    assert result.content_type == "text/plain; charset=utf-8"
    assert result.duration_ms is not None and result.duration_ms >= 0.0

    header_map = {h.name.lower(): h for h in result.headers}
    assert header_map["x-observed-host"].value == f"app.example.test:{port}"
    assert header_map["set-cookie"].value == "[REDACTED]"
    assert header_map["set-cookie"].redacted is True


def test_http_follows_validated_redirect(monkeypatch) -> None:
    server, port = _start_test_http_server()
    _allow_local_ip_in_http_tests(monkeypatch)

    async def fake_resolve_dns(hostname: str, port: int = 80, timeout_seconds: float = 5.0):
        from app.schemas.response import DnsResult

        return DnsResult(
            hostname=hostname,
            ipv4_addresses=["127.0.0.1"],
            status="success",
            duration_ms=1.0,
        )

    monkeypatch.setattr(http_service, "resolve_dns", fake_resolve_dns)

    validated = ValidatedURL(
        original_url=f"http://app.example.test:{port}/redirect",
        normalized_url=f"http://app.example.test:{port}/redirect",
        scheme="http",
        hostname="app.example.test",
        port=port,
        path_and_query="/redirect",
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
    assert result.redirect_count == 1
    assert len(result.redirect_chain) == 1
    assert result.final_url == f"http://app.example.test:{port}/ok"


def test_http_error_status_code_404_recorded(monkeypatch) -> None:
    server, port = _start_test_http_server()
    _allow_local_ip_in_http_tests(monkeypatch)

    validated = ValidatedURL(
        original_url=f"http://app.example.test:{port}/not-found",
        normalized_url=f"http://app.example.test:{port}/not-found",
        scheme="http",
        hostname="app.example.test",
        port=port,
        path_and_query="/not-found",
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
    assert result.status_code == 404
    assert result.response_size_bytes == len(b"missing")


def test_http_timeout(monkeypatch) -> None:
    server, port = _start_test_http_server()
    _allow_local_ip_in_http_tests(monkeypatch)

    validated = ValidatedURL(
        original_url=f"http://app.example.test:{port}/slow",
        normalized_url=f"http://app.example.test:{port}/slow",
        scheme="http",
        hostname="app.example.test",
        port=port,
        path_and_query="/slow",
        is_ip_literal=False,
    )

    try:
        result = asyncio.run(
            http_service.inspect_http(
                validated_url=validated,
                pinned_ip="127.0.0.1",
                http_timeout_seconds=0.1,
                allowed_ports=[80, 443, port],
            )
        )
    finally:
        server.shutdown()
        server.server_close()

    assert result.status == "failed"
    assert result.error_code == ErrorCode.HTTP_TIMEOUT.value
    assert result.duration_ms is None


def test_http_oversized_response_rejected(monkeypatch) -> None:
    server, port = _start_test_http_server()
    _allow_local_ip_in_http_tests(monkeypatch)

    try:
        for path in ("/large-declared", "/large-stream"):
            validated = ValidatedURL(
                original_url=f"http://app.example.test:{port}{path}",
                normalized_url=f"http://app.example.test:{port}{path}",
                scheme="http",
                hostname="app.example.test",
                port=port,
                path_and_query=path,
                is_ip_literal=False,
            )
            result = asyncio.run(
                http_service.inspect_http(
                    validated_url=validated,
                    pinned_ip="127.0.0.1",
                    max_response_bytes=512,
                    allowed_ports=[80, 443, port],
                )
            )
            assert result.status == "failed"
            assert result.error_code == ErrorCode.RESPONSE_TOO_LARGE.value
            assert result.duration_ms is None
    finally:
        server.shutdown()
        server.server_close()


def test_http_excessive_redirects_rejected(monkeypatch) -> None:
    server, port = _start_test_http_server()
    _allow_local_ip_in_http_tests(monkeypatch)

    async def fake_resolve_dns(hostname: str, port: int = 80, timeout_seconds: float = 5.0):
        from app.schemas.response import DnsResult

        return DnsResult(
            hostname=hostname,
            ipv4_addresses=["127.0.0.1"],
            status="success",
            duration_ms=1.0,
        )

    monkeypatch.setattr(http_service, "resolve_dns", fake_resolve_dns)

    validated = ValidatedURL(
        original_url=f"http://app.example.test:{port}/loop",
        normalized_url=f"http://app.example.test:{port}/loop",
        scheme="http",
        hostname="app.example.test",
        port=port,
        path_and_query="/loop",
        is_ip_literal=False,
    )

    try:
        result = asyncio.run(
            http_service.inspect_http(
                validated_url=validated,
                pinned_ip="127.0.0.1",
                max_redirects=2,
                allowed_ports=[80, 443, port],
            )
        )
    finally:
        server.shutdown()
        server.server_close()

    assert result.status == "failed"
    assert result.error_code == ErrorCode.REDIRECT_REJECTED.value
    assert result.redirect_count == 2
