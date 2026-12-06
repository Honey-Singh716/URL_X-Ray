import asyncio
import ipaddress
import socket
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterator, Tuple

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_app_settings, get_db
from app.core.config import Settings
from app.core.exceptions import ErrorCode
from app.main import app
from app.models.database import Base, create_engine_and_sessionmaker
from app.schemas.response import DnsResult
from app.services import http_service, investigation_service, tcp_service
from app.utils import ip_validator


@pytest.fixture
def isolated_client(tmp_path: Path) -> Iterator[Tuple[TestClient, Settings]]:
    db_file = tmp_path / "test_xray.db"
    db_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    test_engine, test_session_factory = create_engine_and_sessionmaker(db_url)

    asyncio.run(_create_tables(test_engine))

    test_settings = Settings(
        database_url=db_url,
        allowed_ports=[80, 443],
        dns_timeout_seconds=2.0,
        tcp_timeout_seconds=2.0,
        tls_timeout_seconds=2.0,
        http_timeout_seconds=3.0,
    )

    async def override_get_db():
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_app_settings] = lambda: test_settings

    try:
        with TestClient(app) as client:
            yield client, test_settings
    finally:
        app.dependency_overrides.clear()
        asyncio.run(test_engine.dispose())


async def _create_tables(target_engine) -> None:
    import app.models.investigation  # noqa: F401

    async with target_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


def _start_local_site() -> Tuple[ThreadingHTTPServer, int]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            body = b"<html><body>URL X-RAY Test</body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Strict-Transport-Security", "max-age=31536000")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Set-Cookie", "session_token=secret_should_be_redacted")
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def test_health_endpoint_returns_ok(isolated_client: Tuple[TestClient, Settings]) -> None:
    client, settings = isolated_client
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == settings.app_name
    assert data["version"] == settings.app_version
    parsed_ts = datetime.fromisoformat(data["timestamp"])
    assert parsed_ts.tzinfo is not None


def test_investigate_rejects_invalid_and_ssrf_urls(
    isolated_client: Tuple[TestClient, Settings],
) -> None:
    client, _settings = isolated_client

    r_empty = client.post("/api/investigate", json={"url": "   "})
    assert r_empty.status_code == 422
    assert r_empty.json()["code"] == ErrorCode.INVALID_URL.value

    r_scheme = client.post("/api/investigate", json={"url": "ftp://example.com"})
    assert r_scheme.status_code == 400
    assert r_scheme.json()["code"] == ErrorCode.INVALID_URL.value

    for ssrf_url in (
        "http://localhost",
        "http://127.0.0.1",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5",
    ):
        resp = client.post("/api/investigate", json={"url": ssrf_url})
        assert resp.status_code == 400
        assert resp.json()["code"] == ErrorCode.SSRF_BLOCKED.value


def test_investigate_blocks_domain_resolving_to_private_ip(
    isolated_client: Tuple[TestClient, Settings], monkeypatch
) -> None:
    client, _settings = isolated_client

    async def fake_resolve_dns(hostname: str, port: int = 80, timeout_seconds: float = 5.0):
        return DnsResult(
            hostname=hostname,
            ipv4_addresses=["10.20.30.40"],
            status="success",
            duration_ms=2.5,
        )

    monkeypatch.setattr(investigation_service, "resolve_dns", fake_resolve_dns)

    resp = client.post("/api/investigate", json={"url": "https://rebind-target.example"})
    assert resp.status_code == 400
    assert resp.json()["code"] == ErrorCode.SSRF_BLOCKED.value


def test_investigate_successful_and_persisted_with_redaction(
    isolated_client: Tuple[TestClient, Settings], monkeypatch
) -> None:
    client, settings = isolated_client
    server, port = _start_local_site()
    settings.allowed_ports = [80, 443, port]

    async def fake_resolve_dns(hostname: str, port: int = 80, timeout_seconds: float = 5.0):
        return DnsResult(
            hostname=hostname,
            ipv4_addresses=["127.0.0.1"],
            status="success",
            duration_ms=3.1,
        )

    monkeypatch.setattr(investigation_service, "resolve_dns", fake_resolve_dns)
    monkeypatch.setattr(
        investigation_service, "validate_resolved_ips", lambda ips: list(ips)
    )
    monkeypatch.setattr(tcp_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))
    monkeypatch.setattr(http_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))
    monkeypatch.setattr(ip_validator, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))

    try:
        resp = client.post(
            "/api/investigate",
            json={"url": f"http://site.example.test:{port}/"},
        )
    finally:
        server.shutdown()
        server.server_close()

    assert resp.status_code == 200
    data = resp.json()
    assert data["overall_status"] == "completed"
    assert data["hostname"] == "site.example.test"
    assert data["dns"]["status"] == "success"
    assert data["tcp"]["status"] == "success"
    assert data["tls"]["status"] == "unavailable"
    assert data["tls"]["verification_status"] == "not_applicable"
    assert data["http"]["status"] == "success"
    assert data["http"]["status_code"] == 200
    assert data["security"]["checked"] is True
    assert data["security"]["present_count"] == 2
    assert data["timing"]["total_ms"] is not None
    assert data["stage_errors"] == []

    # Verify Set-Cookie secret was redacted before returning & persisting
    fetched = client.get(f"/api/history/{data['id']}")
    assert fetched.status_code == 200
    headers = {h["name"].lower(): h for h in fetched.json()["http"]["headers"]}
    assert headers["set-cookie"]["value"] == "[REDACTED]"
    assert headers["set-cookie"]["redacted"] is True


def test_investigate_partial_failure_dns_ok_tcp_refused(
    isolated_client: Tuple[TestClient, Settings], monkeypatch
) -> None:
    client, settings = isolated_client

    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.bind(("127.0.0.1", 0))
    closed_port = probe.getsockname()[1]
    probe.close()

    settings.allowed_ports = [80, 443, closed_port]
    settings.tcp_timeout_seconds = 5.0

    async def fake_resolve_dns(hostname: str, port: int = 80, timeout_seconds: float = 5.0):
        return DnsResult(
            hostname=hostname,
            ipv4_addresses=["127.0.0.1"],
            status="success",
            duration_ms=4.2,
        )

    monkeypatch.setattr(investigation_service, "resolve_dns", fake_resolve_dns)
    monkeypatch.setattr(
        investigation_service, "validate_resolved_ips", lambda ips: list(ips)
    )
    monkeypatch.setattr(tcp_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))

    resp = client.post(
        "/api/investigate",
        json={"url": f"https://closed.example.test:{closed_port}/"},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["overall_status"] == "partially_completed"
    assert data["dns"]["status"] == "success"
    assert data["dns"]["ipv4_addresses"] == ["127.0.0.1"]
    assert data["tcp"]["status"] == "failed"
    assert data["tcp"]["error_code"] == ErrorCode.TCP_CONNECTION_FAILED.value
    assert data["tls"]["status"] == "skipped"
    assert data["http"]["status"] == "skipped"
    assert data["security"]["checked"] is False
    assert data["timing"]["dns_ms"] == 4.2
    assert data["timing"]["tcp_ms"] is None
    assert len(data["stage_errors"]) == 1
    assert data["stage_errors"][0]["stage"] == "tcp"


def test_investigate_partial_failure_tls_verification_failed(
    isolated_client: Tuple[TestClient, Settings], monkeypatch
) -> None:
    client, settings = isolated_client
    server, port = _start_local_site()
    settings.allowed_ports = [80, 443, port]

    async def fake_resolve_dns(hostname: str, port: int = 443, timeout_seconds: float = 5.0):
        return DnsResult(
            hostname=hostname,
            ipv4_addresses=["127.0.0.1"],
            status="success",
            duration_ms=3.0,
        )

    async def fake_inspect_tls(
        hostname: str,
        target_ip: str,
        port: int = 443,
        timeout_seconds: float = 5.0,
        ca_file=None,
    ):
        from app.schemas.response import TlsResult

        return TlsResult(
            status="failed",
            verification_status="failed",
            duration_ms=None,
            error_code=ErrorCode.CERTIFICATE_VERIFICATION_FAILED.value,
            error_message="TLS certificate verification failed: self-signed certificate",
        )

    monkeypatch.setattr(investigation_service, "resolve_dns", fake_resolve_dns)
    monkeypatch.setattr(
        investigation_service, "validate_resolved_ips", lambda ips: list(ips)
    )
    monkeypatch.setattr(tcp_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))
    monkeypatch.setattr(investigation_service, "inspect_tls", fake_inspect_tls)

    try:
        resp = client.post(
            "/api/investigate",
            json={"url": f"https://untrusted.example.test:{port}/"},
        )
    finally:
        server.shutdown()
        server.server_close()

    assert resp.status_code == 200
    data = resp.json()
    assert data["overall_status"] == "partially_completed"
    assert data["dns"]["status"] == "success"
    assert data["tcp"]["status"] == "success"
    assert data["tls"]["status"] == "failed"
    assert data["tls"]["verification_status"] == "failed"
    assert data["http"]["status"] == "skipped"
    assert data["security"]["checked"] is False
    assert data["timing"]["dns_ms"] == 3.0
    assert data["timing"]["tcp_ms"] is not None
    assert data["timing"]["tls_ms"] is None
    assert len(data["stage_errors"]) == 1
    assert data["stage_errors"][0]["stage"] == "tls"


def test_investigate_failed_when_dns_fails(
    isolated_client: Tuple[TestClient, Settings], monkeypatch
) -> None:
    client, _settings = isolated_client

    async def fake_resolve_dns(hostname: str, port: int = 443, timeout_seconds: float = 5.0):
        return DnsResult(
            hostname=hostname,
            status="failed",
            duration_ms=None,
            error_code=ErrorCode.DNS_RESOLUTION_FAILED.value,
            error_message="NXDOMAIN",
        )

    monkeypatch.setattr(investigation_service, "resolve_dns", fake_resolve_dns)

    resp = client.post("/api/investigate", json={"url": "https://missing.example.invalid"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["overall_status"] == "failed"
    assert data["dns"]["status"] == "failed"
    assert data["tcp"]["status"] == "skipped"
    assert data["tls"]["status"] == "skipped"
    assert data["http"]["status"] == "skipped"
    assert len(data["stage_errors"]) == 1
    assert data["stage_errors"][0]["stage"] == "dns"


def test_history_filter_sort_delete_and_rerun(
    isolated_client: Tuple[TestClient, Settings], monkeypatch
) -> None:
    client, _settings = isolated_client

    async def fake_resolve_dns_fail(hostname: str, port: int = 443, timeout_seconds: float = 5.0):
        return DnsResult(
            hostname=hostname,
            status="failed",
            duration_ms=None,
            error_code=ErrorCode.DNS_RESOLUTION_FAILED.value,
            error_message="DNS failed",
        )

    monkeypatch.setattr(investigation_service, "resolve_dns", fake_resolve_dns_fail)

    r1 = client.post("/api/investigate", json={"url": "https://alpha.example.invalid"})
    r2 = client.post("/api/investigate", json={"url": "https://beta.example.invalid"})
    assert r1.status_code == 200 and r2.status_code == 200
    id1 = r1.json()["id"]
    id2 = r2.json()["id"]

    # List newest first
    hist = client.get("/api/history?sort=newest")
    assert hist.status_code == 200
    hist_data = hist.json()
    assert hist_data["total"] == 2
    assert [item["id"] for item in hist_data["items"]] == [id2, id1]

    # Search filter
    filtered = client.get("/api/history?search=alpha&status=failed")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == id1

    # Rerun creates a new investigation record
    rerun = client.post(f"/api/history/{id1}/rerun")
    assert rerun.status_code == 200
    rerun_data = rerun.json()
    assert rerun_data["id"] != id1
    assert rerun_data["hostname"] == "alpha.example.invalid"

    # Delete original record
    deleted = client.delete(f"/api/history/{id1}")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True, "id": id1}

    # Verify deleted record returns 404
    missing = client.get(f"/api/history/{id1}")
    assert missing.status_code == 404
    assert missing.json()["code"] == ErrorCode.NOT_FOUND.value
