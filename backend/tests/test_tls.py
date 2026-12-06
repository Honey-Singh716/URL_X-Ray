import asyncio
import datetime
import ipaddress
import socket
import ssl
import threading
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from app.core.exceptions import ErrorCode
from app.services import tls_service


def _create_ca_and_leaf(
    tmp_path: Path,
    san_dns: str = "test.example.local",
    expired: bool = False,
) -> tuple[Path, Path, Path]:
    now = datetime.datetime.now(datetime.timezone.utc)

    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "URL X-RAY Test CA")])
    ca_ski = x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key())
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(ca_ski, critical=False)
        .sign(ca_key, hashes.SHA256())
    )

    leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    leaf_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, san_dns)])
    if expired:
        not_before = now - datetime.timedelta(days=10)
        not_after = now - datetime.timedelta(days=1)
    else:
        not_before = now - datetime.timedelta(hours=1)
        not_after = now + datetime.timedelta(days=10)

    leaf_cert = (
        x509.CertificateBuilder()
        .subject_name(leaf_name)
        .issuer_name(ca_name)
        .public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before)
        .not_valid_after(not_after)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=True,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(ca_ski),
            critical=False,
        )
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(san_dns)]), critical=False)
        .sign(ca_key, hashes.SHA256())
    )

    ca_path = tmp_path / "ca.pem"
    cert_path = tmp_path / "leaf.pem"
    key_path = tmp_path / "leaf.key"

    ca_path.write_bytes(ca_cert.public_bytes(serialization.Encoding.PEM))
    cert_path.write_bytes(leaf_cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        leaf_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    return ca_path, cert_path, key_path


def _start_tls_server(cert_path: Path, key_path: Path) -> tuple[int, threading.Thread, socket.socket]:
    server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_ctx.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))

    raw_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    raw_server.bind(("127.0.0.1", 0))
    raw_server.listen(2)
    port = raw_server.getsockname()[1]

    def serve() -> None:
        while True:
            try:
                client_sock, _ = raw_server.accept()
            except OSError:
                break
            try:
                with server_ctx.wrap_socket(client_sock, server_side=True) as tls_conn:
                    tls_conn.recv(1024)
            except (ssl.SSLError, OSError):
                pass
            finally:
                try:
                    client_sock.close()
                except OSError:
                    pass

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    return port, thread, raw_server


def test_tls_rejects_loopback_ip_by_default() -> None:
    result = asyncio.run(tls_service.inspect_tls("example.com", "127.0.0.1", 443))
    assert result.status == "failed"
    assert result.error_code == ErrorCode.SSRF_BLOCKED.value
    assert result.duration_ms is None


def test_tls_valid_certificate(tmp_path: Path, monkeypatch) -> None:
    ca_path, cert_path, key_path = _create_ca_and_leaf(tmp_path, san_dns="valid.example.test")
    port, thread, raw_server = _start_tls_server(cert_path, key_path)

    monkeypatch.setattr(tls_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))

    try:
        result = asyncio.run(
            tls_service.inspect_tls(
                hostname="valid.example.test",
                target_ip="127.0.0.1",
                port=port,
                timeout_seconds=3.0,
                ca_file=str(ca_path),
            )
        )
    finally:
        raw_server.close()
        thread.join(timeout=1.0)

    assert result.status == "success"
    assert result.verification_status == "verified"
    assert result.tls_version is not None
    assert result.cipher_suite is not None
    assert "valid.example.test" in (result.subject or "")
    assert "URL X-RAY Test CA" in (result.issuer or "")
    assert result.san_names == ["valid.example.test"]
    assert result.valid_from is not None
    assert result.valid_until is not None
    assert result.duration_ms is not None and result.duration_ms >= 0.0


def test_tls_untrusted_certificate_rejected(tmp_path: Path, monkeypatch) -> None:
    _ca_path, cert_path, key_path = _create_ca_and_leaf(tmp_path, san_dns="untrusted.example.test")
    port, thread, raw_server = _start_tls_server(cert_path, key_path)

    monkeypatch.setattr(tls_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))

    try:
        # Omit ca_file so default system trust store rejects self-signed test CA
        result = asyncio.run(
            tls_service.inspect_tls(
                hostname="untrusted.example.test",
                target_ip="127.0.0.1",
                port=port,
                timeout_seconds=3.0,
            )
        )
    finally:
        raw_server.close()
        thread.join(timeout=1.0)

    assert result.status == "failed"
    assert result.verification_status == "failed"
    assert result.error_code == ErrorCode.CERTIFICATE_VERIFICATION_FAILED.value
    assert result.duration_ms is None


def test_tls_expired_certificate_rejected(tmp_path: Path, monkeypatch) -> None:
    ca_path, cert_path, key_path = _create_ca_and_leaf(
        tmp_path, san_dns="expired.example.test", expired=True
    )
    port, thread, raw_server = _start_tls_server(cert_path, key_path)

    monkeypatch.setattr(tls_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))

    try:
        result = asyncio.run(
            tls_service.inspect_tls(
                hostname="expired.example.test",
                target_ip="127.0.0.1",
                port=port,
                timeout_seconds=3.0,
                ca_file=str(ca_path),
            )
        )
    finally:
        raw_server.close()
        thread.join(timeout=1.0)

    assert result.status == "failed"
    assert result.verification_status == "failed"
    assert result.error_code == ErrorCode.CERTIFICATE_VERIFICATION_FAILED.value
    assert result.duration_ms is None


def test_tls_hostname_mismatch_rejected(tmp_path: Path, monkeypatch) -> None:
    ca_path, cert_path, key_path = _create_ca_and_leaf(tmp_path, san_dns="expected.example.test")
    port, thread, raw_server = _start_tls_server(cert_path, key_path)

    monkeypatch.setattr(tls_service, "validate_ip_address", lambda ip: ipaddress.ip_address(ip))

    try:
        result = asyncio.run(
            tls_service.inspect_tls(
                hostname="wrong.example.test",
                target_ip="127.0.0.1",
                port=port,
                timeout_seconds=3.0,
                ca_file=str(ca_path),
            )
        )
    finally:
        raw_server.close()
        thread.join(timeout=1.0)

    assert result.status == "failed"
    assert result.verification_status == "failed"
    assert result.error_code == ErrorCode.CERTIFICATE_VERIFICATION_FAILED.value
    assert result.duration_ms is None
