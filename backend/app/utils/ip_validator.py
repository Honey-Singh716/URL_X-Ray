"""IP address validation and SSRF range filtering utilities."""

import ipaddress
from typing import Iterable, List, Union

from app.core.exceptions import AppError, ErrorCode
from app.core.security import BLOCKED_IP_NETWORKS

IPAddress = Union[ipaddress.IPv4Address, ipaddress.IPv6Address]


def _check_single_ip_safe(ip_obj: IPAddress) -> None:
    """Raise AppError(SSRF_BLOCKED) if an IP address is non-public or blocked."""
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped is not None:
            _check_single_ip_safe(ip_obj.ipv4_mapped)
        if ip_obj.sixtofour is not None:
            _check_single_ip_safe(ip_obj.sixtofour)
        if ip_obj.teredo is not None:
            _check_single_ip_safe(ip_obj.teredo[0])
            _check_single_ip_safe(ip_obj.teredo[1])

    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    ):
        raise AppError(
            code=ErrorCode.SSRF_BLOCKED,
            message=f"Target IP address '{ip_obj}' is in a restricted or non-public range.",
            status_code=400,
        )

    for network in BLOCKED_IP_NETWORKS:
        if ip_obj.version == network.version and ip_obj in network:
            raise AppError(
                code=ErrorCode.SSRF_BLOCKED,
                message=f"Target IP address '{ip_obj}' is blocked by SSRF policy.",
                status_code=400,
            )


def validate_ip_address(ip_str: str) -> IPAddress:
    """Parse and validate a single IPv4/IPv6 address against SSRF restrictions."""
    cleaned = ip_str.strip()
    if "%" in cleaned:
        # Reject IPv6 zone identifiers (e.g. fe80::1%eth0)
        raise AppError(
            code=ErrorCode.SSRF_BLOCKED,
            message="Scoped IPv6 addresses with zone identifiers are not allowed.",
            status_code=400,
        )

    try:
        ip_obj = ipaddress.ip_address(cleaned)
    except ValueError as exc:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message=f"Invalid IP address: '{ip_str}'.",
            status_code=400,
        ) from exc

    _check_single_ip_safe(ip_obj)
    return ip_obj


def validate_resolved_ips(ip_addresses: Iterable[str]) -> List[str]:
    """Validate every resolved IP address and return normalized valid IP strings.

    If ANY resolved IP address belongs to a restricted/private/metadata range,
    rejects the entire target to prevent DNS rebinding and mixed-record bypasses.
    """
    validated: List[str] = []
    for raw_ip in ip_addresses:
        ip_obj = validate_ip_address(raw_ip)
        normalized = str(ip_obj)
        if normalized not in validated:
            validated.append(normalized)

    if not validated:
        raise AppError(
            code=ErrorCode.DNS_RESOLUTION_FAILED,
            message="No usable IP addresses were resolved for the target hostname.",
            status_code=400,
        )

    return validated


def is_ip_literal(host: str) -> bool:
    """Return True if the host string parses as an IPv4 or IPv6 literal."""
    cleaned = host.strip("[]")
    if "%" in cleaned:
        return True
    try:
        ipaddress.ip_address(cleaned)
        return True
    except ValueError:
        return False
