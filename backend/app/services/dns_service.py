"""DNS resolution diagnostic service."""

import asyncio
import ipaddress
import socket
from typing import List, Tuple

from app.core.exceptions import ErrorCode
from app.schemas.response import DnsResult
from app.services.timing_service import MonotonicTimer
from app.utils.ip_validator import is_ip_literal


def _blocking_getaddrinfo(hostname: str, port: int) -> Tuple[List[str], List[str]]:
    """Run blocking socket.getaddrinfo and partition unique IPv4/IPv6 addresses."""
    infos = socket.getaddrinfo(
        hostname,
        port,
        family=socket.AF_UNSPEC,
        type=socket.SOCK_STREAM,
    )

    ipv4: List[str] = []
    ipv6: List[str] = []

    for family, _socktype, _proto, _canonname, sockaddr in infos:
        raw_ip = str(sockaddr[0])
        # Preserve scope id rejection visibility by keeping raw IP if scoped, else normalize
        if "%" in raw_ip:
            if family == socket.AF_INET6 and raw_ip not in ipv6:
                ipv6.append(raw_ip)
            continue

        try:
            parsed = ipaddress.ip_address(raw_ip)
        except ValueError:
            continue

        normalized = str(parsed)
        if parsed.version == 4 and normalized not in ipv4:
            ipv4.append(normalized)
        elif parsed.version == 6 and normalized not in ipv6:
            ipv6.append(normalized)

    return ipv4, ipv6


async def resolve_dns(
    hostname: str,
    port: int = 443,
    timeout_seconds: float = 5.0,
) -> DnsResult:
    """Resolve hostname to IPv4 and IPv6 addresses without blocking the event loop."""
    cleaned_host = hostname.strip().lower()

    if is_ip_literal(cleaned_host):
        stripped = cleaned_host.strip("[]")
        try:
            ip_obj = ipaddress.ip_address(stripped)
            ipv4 = [str(ip_obj)] if ip_obj.version == 4 else []
            ipv6 = [str(ip_obj)] if ip_obj.version == 6 else []
        except ValueError:
            ipv4, ipv6 = [], []

        return DnsResult(
            hostname=cleaned_host,
            ipv4_addresses=ipv4,
            ipv6_addresses=ipv6,
            duration_ms=None,
            status="skipped",
            error_code=None,
            error_message="Target is an IP literal; DNS resolution was not required.",
        )

    timer = MonotonicTimer()
    try:
        with timer:
            ipv4, ipv6 = await asyncio.wait_for(
                asyncio.to_thread(_blocking_getaddrinfo, cleaned_host, port),
                timeout=timeout_seconds,
            )
    except asyncio.TimeoutError:
        return DnsResult(
            hostname=cleaned_host,
            duration_ms=None,
            status="failed",
            error_code=ErrorCode.DNS_RESOLUTION_FAILED.value,
            error_message=f"DNS resolution timed out after {timeout_seconds:.1f}s.",
        )
    except socket.gaierror as exc:
        return DnsResult(
            hostname=cleaned_host,
            duration_ms=None,
            status="failed",
            error_code=ErrorCode.DNS_RESOLUTION_FAILED.value,
            error_message=f"DNS resolution failed for '{cleaned_host}': {exc.strerror or str(exc)}.",
        )
    except OSError as exc:
        return DnsResult(
            hostname=cleaned_host,
            duration_ms=None,
            status="failed",
            error_code=ErrorCode.DNS_RESOLUTION_FAILED.value,
            error_message=f"DNS lookup error for '{cleaned_host}': {str(exc)}.",
        )

    if not ipv4 and not ipv6:
        return DnsResult(
            hostname=cleaned_host,
            duration_ms=None,
            status="failed",
            error_code=ErrorCode.DNS_RESOLUTION_FAILED.value,
            error_message=f"No A or AAAA records returned for '{cleaned_host}'.",
        )

    return DnsResult(
        hostname=cleaned_host,
        ipv4_addresses=ipv4,
        ipv6_addresses=ipv6,
        duration_ms=timer.duration_ms,
        status="success",
    )
