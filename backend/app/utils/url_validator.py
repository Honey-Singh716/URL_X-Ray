"""URL parsing, normalization, and SSRF pre-flight validation utilities."""

from dataclasses import dataclass
from typing import Iterable, Optional
from urllib.parse import urlparse, urlunparse

from app.core.exceptions import AppError, ErrorCode
from app.core.security import ALLOWED_SCHEMES, BLOCKED_HOSTNAMES, BLOCKED_HOSTNAME_SUFFIXES
from app.utils.ip_validator import is_ip_literal, validate_ip_address

MAX_URL_LENGTH = 2048


@dataclass(frozen=True)
class ValidatedURL:
    """Validated and normalized target URL metadata."""

    original_url: str
    normalized_url: str
    scheme: str
    hostname: str
    port: int
    path_and_query: str
    is_ip_literal: bool


def _is_blocked_hostname(hostname: str) -> bool:
    if hostname in BLOCKED_HOSTNAMES:
        return True
    return any(hostname.endswith(suffix) for suffix in BLOCKED_HOSTNAME_SUFFIXES)


def _validate_domain_syntax(hostname: str) -> None:
    """Ensure domain name labels conform to basic DNS hostname syntax."""
    if not hostname or len(hostname) > 253:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="Target hostname is empty or exceeds maximum DNS length.",
            status_code=400,
        )

    # Convert IDN domains to ASCII punycode to inspect labels safely
    try:
        ascii_host = hostname.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="Target hostname contains invalid internationalized characters.",
            status_code=400,
        ) from exc

    labels = ascii_host.split(".")
    if len(labels) < 2:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="Target hostname must be a fully qualified domain name or public IP address.",
            status_code=400,
        )

    if any(not label or len(label) > 63 for label in labels):
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="Target hostname contains invalid DNS labels.",
            status_code=400,
        )

    # Reject obfuscated numeric IP notations (e.g. octal 0177.0.0.1, hex 0x7f.0.0.1)
    if all(
        label.isdigit() or label.startswith("0x")
        for label in labels
    ):
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="Non-standard numeric IP notation is not permitted.",
            status_code=400,
        )

    for label in labels:
        if label.startswith("-") or label.endswith("-"):
            raise AppError(
                code=ErrorCode.INVALID_URL,
                message="Target hostname contains malformed DNS labels.",
                status_code=400,
            )
        if not all(ch.isalnum() or ch == "-" for ch in label):
            raise AppError(
                code=ErrorCode.INVALID_URL,
                message="Target hostname contains unsupported characters.",
                status_code=400,
            )


def validate_target_url(
    raw_url: str,
    allowed_ports: Optional[Iterable[int]] = None,
) -> ValidatedURL:
    """Validate an arbitrary URL against syntax, port, scheme, and SSRF rules."""
    if not isinstance(raw_url, str):
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="URL must be a string.",
            status_code=400,
        )

    cleaned = raw_url.strip()
    if not cleaned:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="Please enter a URL to investigate.",
            status_code=400,
        )

    if len(cleaned) > MAX_URL_LENGTH:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message=f"URL exceeds maximum length of {MAX_URL_LENGTH} characters.",
            status_code=400,
        )

    if any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="URL must not contain whitespace or control characters.",
            status_code=400,
        )

    try:
        parsed = urlparse(cleaned)
    except ValueError as exc:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="The provided URL could not be parsed.",
            status_code=400,
        ) from exc

    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="Only HTTP and HTTPS URLs are supported.",
            status_code=400,
        )

    if not parsed.netloc or not parsed.hostname:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="The URL must include a valid hostname.",
            status_code=400,
        )

    if parsed.username is not None or parsed.password is not None:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="URLs containing embedded credentials are not permitted.",
            status_code=400,
        )

    try:
        port = parsed.port
    except ValueError as exc:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="The URL contains an invalid port number.",
            status_code=400,
        ) from exc

    effective_port = port if port is not None else (443 if scheme == "https" else 80)
    permitted_ports = set(allowed_ports) if allowed_ports is not None else {80, 443}
    if effective_port not in permitted_ports:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message=f"Port {effective_port} is not allowed. Permitted ports: {sorted(permitted_ports)}.",
            status_code=400,
        )

    hostname = parsed.hostname.lower().rstrip(".")
    if not hostname:
        raise AppError(
            code=ErrorCode.INVALID_URL,
            message="The URL must include a valid hostname.",
            status_code=400,
        )

    if _is_blocked_hostname(hostname):
        raise AppError(
            code=ErrorCode.SSRF_BLOCKED,
            message=f"Target hostname '{hostname}' is blocked by SSRF policy.",
            status_code=400,
        )

    ip_literal = is_ip_literal(hostname)
    if ip_literal:
        validate_ip_address(hostname)
    else:
        _validate_domain_syntax(hostname)

    # Reconstruct normalized URL without fragment
    default_port = 443 if scheme == "https" else 80
    host_for_netloc = f"[{hostname}]" if ":" in hostname else hostname
    netloc = (
        host_for_netloc
        if effective_port == default_port
        else f"{host_for_netloc}:{effective_port}"
    )
    path = parsed.path or "/"
    normalized_url = urlunparse((scheme, netloc, path, "", parsed.query, ""))
    path_and_query = f"{path}?{parsed.query}" if parsed.query else path

    return ValidatedURL(
        original_url=cleaned,
        normalized_url=normalized_url,
        scheme=scheme,
        hostname=hostname,
        port=effective_port,
        path_and_query=path_and_query,
        is_ip_literal=ip_literal,
    )
