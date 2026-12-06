"""TLS handshake and X.509 certificate verification diagnostic service."""

import asyncio
import socket
import ssl
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.core.exceptions import AppError, ErrorCode
from app.schemas.response import TlsResult
from app.services.timing_service import MonotonicTimer
from app.utils.ip_validator import validate_ip_address


def _format_rdn(rdn_sequence: Tuple[Any, ...]) -> Optional[str]:
    """Convert Python ssl getpeercert subject/issuer tuples into a readable string."""
    parts: List[str] = []
    for rdn in rdn_sequence:
        for attr in rdn:
            if isinstance(attr, tuple) and len(attr) == 2:
                key, value = attr
                parts.append(f"{key}={value}")
    return ", ".join(parts) if parts else None


def _parse_cert_time(raw_time: Optional[str]) -> Optional[str]:
    """Convert OpenSSL ASN.1 certificate timestamp string to ISO 8601 UTC."""
    if not raw_time:
        return None
    try:
        epoch_seconds = ssl.cert_time_to_seconds(raw_time)
        return datetime.fromtimestamp(epoch_seconds, tz=timezone.utc).isoformat()
    except (ValueError, OSError):
        return raw_time


def _blocking_tls_handshake(
    hostname: str,
    target_ip: str,
    port: int,
    timeout_seconds: float,
    ca_file: Optional[str] = None,
) -> TlsResult:
    """Connect TCP to `target_ip:port` and measure ONLY the TLS handshake with SNI `hostname`."""
    context = ssl.create_default_context(cafile=ca_file)
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED

    raw_sock: Optional[socket.socket] = None
    tls_sock: Optional[ssl.SSLSocket] = None
    try:
        # Establish TCP first so TLS timer isolates the TLS handshake stage.
        raw_sock = socket.create_connection((target_ip, port), timeout=timeout_seconds)
        raw_sock.settimeout(timeout_seconds)

        tls_sock = context.wrap_socket(
            raw_sock,
            server_hostname=hostname,
            do_handshake_on_connect=False,
        )
        # Ownership transferred to tls_sock
        raw_sock = None

        timer = MonotonicTimer()
        with timer:
            tls_sock.do_handshake()

        cert: Dict[str, Any] = tls_sock.getpeercert() or {}
        cipher_info = tls_sock.cipher()
        cipher_suite = cipher_info[0] if cipher_info else None
        cipher_bits = int(cipher_info[2]) if cipher_info and cipher_info[2] is not None else None

        san_names = [
            str(value)
            for kind, value in cert.get("subjectAltName", ())
            if kind == "DNS"
        ]

        return TlsResult(
            status="success",
            tls_version=tls_sock.version(),
            cipher_suite=cipher_suite,
            cipher_bits=cipher_bits,
            subject=_format_rdn(cert.get("subject", ())),
            issuer=_format_rdn(cert.get("issuer", ())),
            valid_from=_parse_cert_time(cert.get("notBefore")),
            valid_until=_parse_cert_time(cert.get("notAfter")),
            san_names=san_names,
            verification_status="verified",
            duration_ms=timer.duration_ms,
        )
    finally:
        if tls_sock is not None:
            try:
                tls_sock.close()
            except OSError:
                pass
        elif raw_sock is not None:
            try:
                raw_sock.close()
            except OSError:
                pass


async def inspect_tls(
    hostname: str,
    target_ip: str,
    port: int = 443,
    timeout_seconds: float = 5.0,
    ca_file: Optional[str] = None,
) -> TlsResult:
    """Perform a verified TLS handshake against `target_ip:port` using SNI `hostname`."""
    try:
        validated_ip = str(validate_ip_address(target_ip))
    except AppError as exc:
        return TlsResult(
            status="failed",
            verification_status="unavailable",
            duration_ms=None,
            error_code=exc.code.value,
            error_message=exc.message,
        )

    try:
        return await asyncio.wait_for(
            asyncio.to_thread(
                _blocking_tls_handshake,
                hostname,
                validated_ip,
                port,
                timeout_seconds,
                ca_file,
            ),
            timeout=timeout_seconds + 0.5,
        )
    except ssl.SSLCertVerificationError as exc:
        reason = getattr(exc, "verify_message", None) or str(exc)
        return TlsResult(
            status="failed",
            verification_status="failed",
            duration_ms=None,
            error_code=ErrorCode.CERTIFICATE_VERIFICATION_FAILED.value,
            error_message=f"TLS certificate verification failed: {reason}",
        )
    except ssl.SSLError as exc:
        return TlsResult(
            status="failed",
            verification_status="unavailable",
            duration_ms=None,
            error_code=ErrorCode.TLS_HANDSHAKE_FAILED.value,
            error_message=f"TLS handshake failed: {getattr(exc, 'reason', None) or str(exc)}",
        )
    except (asyncio.TimeoutError, socket.timeout, TimeoutError):
        return TlsResult(
            status="failed",
            verification_status="unavailable",
            duration_ms=None,
            error_code=ErrorCode.TLS_HANDSHAKE_FAILED.value,
            error_message=f"TLS handshake timed out after {timeout_seconds:.1f}s.",
        )
    except OSError as exc:
        return TlsResult(
            status="failed",
            verification_status="unavailable",
            duration_ms=None,
            error_code=ErrorCode.TLS_HANDSHAKE_FAILED.value,
            error_message=f"TLS connection error: {exc.strerror or str(exc)}.",
        )
