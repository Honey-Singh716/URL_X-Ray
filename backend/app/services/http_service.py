"""HTTP request, redirect-chain, and IP-pinned SSRF-safe diagnostic service."""

import ssl
from typing import Iterable, List, Optional, Tuple
from urllib.parse import urljoin

import httpcore
import httpx

from app.core.exceptions import AppError, ErrorCode
from app.schemas.response import HttpHeaderItem, HttpResult, RedirectHop
from app.services.dns_service import resolve_dns
from app.services.timing_service import MonotonicTimer
from app.utils.ip_validator import validate_ip_address, validate_resolved_ips
from app.utils.sanitization import sanitize_headers
from app.utils.url_validator import ValidatedURL, validate_target_url

REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
USER_AGENT = "URL-X-RAY/0.1 (Network Diagnostic Inspector)"


class PinnedIPNetworkBackend(httpcore.AsyncNetworkBackend):
    """Async network backend that forces TCP connections to a pre-validated IP address.

    This prevents DNS rebinding / TOCTOU between DNS validation and HTTP connection
    while keeping the original hostname for HTTP Host headers and TLS SNI verification.
    """

    def __init__(self, expected_hostname: str, pinned_ip: str) -> None:
        self._inner = httpcore.AsyncNetworkBackend  # type marker
        self._anyio = httpcore._backends.anyio.AnyIOBackend()
        self.expected_hostname = expected_hostname.strip("[]").lower().rstrip(".")
        self.pinned_ip = str(validate_ip_address(pinned_ip))

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: Optional[float] = None,
        local_address: Optional[str] = None,
        socket_options: Optional[Iterable[object]] = None,
    ) -> httpcore.AsyncNetworkStream:
        cleaned_host = host.strip("[]").lower().rstrip(".")
        if cleaned_host != self.expected_hostname and cleaned_host != self.pinned_ip:
            raise AppError(
                code=ErrorCode.SSRF_BLOCKED,
                message=f"Blocked unexpected connection attempt to '{host}'.",
                status_code=400,
            )

        validated_ip = str(validate_ip_address(self.pinned_ip))
        return await self._anyio.connect_tcp(
            host=validated_ip,
            port=port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,  # type: ignore[arg-type]
        )

    async def connect_unix_socket(
        self,
        path: str,
        timeout: Optional[float] = None,
        socket_options: Optional[Iterable[object]] = None,
    ) -> httpcore.AsyncNetworkStream:
        raise AppError(
            code=ErrorCode.SSRF_BLOCKED,
            message="Unix domain socket connections are prohibited.",
            status_code=400,
        )

    async def sleep(self, seconds: float) -> None:
        await self._anyio.sleep(seconds)


class PinnedAsyncHTTPTransport(httpx.AsyncHTTPTransport):
    """HTTPX async transport bound to a pre-validated destination IP."""

    def __init__(
        self,
        expected_hostname: str,
        pinned_ip: str,
        ca_file: Optional[str] = None,
    ) -> None:
        ssl_context = ssl.create_default_context(cafile=ca_file)
        ssl_context.check_hostname = True
        ssl_context.verify_mode = ssl.CERT_REQUIRED

        super().__init__(
            verify=ssl_context,
            trust_env=False,
            http1=True,
            http2=False,
            retries=0,
        )

        self._pool = httpcore.AsyncConnectionPool(
            ssl_context=ssl_context,
            http1=True,
            http2=False,
            retries=0,
            network_backend=PinnedIPNetworkBackend(
                expected_hostname=expected_hostname,
                pinned_ip=pinned_ip,
            ),
        )


def _classify_httpx_exception(exc: Exception) -> Tuple[ErrorCode, str]:
    """Map HTTPX/httpcore/SSL exceptions to standardized ErrorCode and safe messages."""
    if isinstance(exc, AppError):
        return exc.code, exc.message

    if isinstance(exc, httpx.TimeoutException):
        return ErrorCode.HTTP_TIMEOUT, "HTTP request timed out before completing."

    # Walk exception causes to identify TLS verification failures accurately
    cursor: Optional[BaseException] = exc
    while cursor is not None:
        if isinstance(cursor, ssl.SSLCertVerificationError):
            reason = getattr(cursor, "verify_message", None) or str(cursor)
            return (
                ErrorCode.CERTIFICATE_VERIFICATION_FAILED,
                f"TLS certificate verification failed during HTTP request: {reason}",
            )
        if isinstance(cursor, ssl.SSLError):
            reason = getattr(cursor, "reason", None) or str(cursor)
            return (
                ErrorCode.TLS_HANDSHAKE_FAILED,
                f"TLS handshake failed during HTTP request: {reason}",
            )
        if isinstance(cursor, AppError):
            return cursor.code, cursor.message
        cursor = cursor.__cause__ or cursor.__context__

    msg = str(exc)
    if "CERTIFICATE_VERIFY_FAILED" in msg:
        return (
            ErrorCode.CERTIFICATE_VERIFICATION_FAILED,
            "TLS certificate verification failed during HTTP request.",
        )

    return ErrorCode.HTTP_REQUEST_FAILED, f"HTTP request failed: {msg}"


async def _resolve_and_validate_hop_ip(
    validated_url: ValidatedURL,
    dns_timeout_seconds: float,
) -> str:
    """Resolve and validate the destination IP for a URL or redirect hop."""
    if validated_url.is_ip_literal:
        return str(validate_ip_address(validated_url.hostname))

    dns_res = await resolve_dns(
        validated_url.hostname,
        port=validated_url.port,
        timeout_seconds=dns_timeout_seconds,
    )
    if dns_res.status == "failed":
        raise AppError(
            code=ErrorCode.DNS_RESOLUTION_FAILED,
            message=dns_res.error_message or "DNS resolution failed for redirect target.",
            status_code=400,
        )

    all_ips = [*dns_res.ipv4_addresses, *dns_res.ipv6_addresses]
    validated_ips = validate_resolved_ips(all_ips)
    # Prefer IPv4 first if present, otherwise first validated IPv6
    for candidate in dns_res.ipv4_addresses:
        if candidate in validated_ips:
            return candidate
    return validated_ips[0]


async def inspect_http(
    validated_url: ValidatedURL,
    pinned_ip: str,
    http_timeout_seconds: float = 10.0,
    dns_timeout_seconds: float = 5.0,
    max_redirects: int = 5,
    max_response_bytes: int = 1_048_576,
    allowed_ports: Optional[Iterable[int]] = None,
    ca_file: Optional[str] = None,
) -> HttpResult:
    """Perform a bounded, SSRF-safe HTTP GET request with explicit redirect validation."""
    current_url = validated_url.normalized_url
    current_host = validated_url.hostname
    current_ip = str(validate_ip_address(pinned_ip))
    redirect_chain: List[RedirectHop] = []

    timer = MonotonicTimer()
    try:
        with timer:
            while True:
                transport = PinnedAsyncHTTPTransport(
                    expected_hostname=current_host,
                    pinned_ip=current_ip,
                    ca_file=ca_file,
                )
                timeout = httpx.Timeout(
                    connect=http_timeout_seconds,
                    read=http_timeout_seconds,
                    write=http_timeout_seconds,
                    pool=http_timeout_seconds,
                )
                async with httpx.AsyncClient(
                    transport=transport,
                    follow_redirects=False,
                    timeout=timeout,
                ) as client:
                    async with client.stream(
                        "GET",
                        current_url,
                        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
                    ) as response:
                        status_code = response.status_code
                        reason_phrase = response.reason_phrase or ""
                        raw_headers = list(response.headers.raw)
                        decoded_headers = [
                            (k.decode("latin-1"), v.decode("latin-1"))
                            for k, v in raw_headers
                        ]

                        if status_code in REDIRECT_STATUS_CODES:
                            location = response.headers.get("location")
                            if not location:
                                return HttpResult(
                                    status="failed",
                                    method="GET",
                                    initial_url=validated_url.normalized_url,
                                    final_url=current_url,
                                    status_code=status_code,
                                    reason_phrase=reason_phrase,
                                    redirect_count=len(redirect_chain),
                                    redirect_chain=redirect_chain,
                                    duration_ms=None,
                                    error_code=ErrorCode.REDIRECT_REJECTED.value,
                                    error_message=(
                                        f"Received redirect status {status_code} without a Location header."
                                    ),
                                )

                            if len(redirect_chain) >= max_redirects:
                                return HttpResult(
                                    status="failed",
                                    method="GET",
                                    initial_url=validated_url.normalized_url,
                                    final_url=current_url,
                                    status_code=status_code,
                                    reason_phrase=reason_phrase,
                                    redirect_count=len(redirect_chain),
                                    redirect_chain=redirect_chain,
                                    duration_ms=None,
                                    error_code=ErrorCode.REDIRECT_REJECTED.value,
                                    error_message=(
                                        f"Exceeded maximum redirect limit of {max_redirects}."
                                    ),
                                )

                            next_raw_url = urljoin(current_url, location.strip())
                            hop = RedirectHop(
                                url=current_url,
                                status_code=status_code,
                                location=next_raw_url,
                                resolved_ip=current_ip,
                            )
                            redirect_chain.append(hop)

                            try:
                                next_validated = validate_target_url(
                                    next_raw_url, allowed_ports=allowed_ports
                                )
                                next_ip = await _resolve_and_validate_hop_ip(
                                    next_validated, dns_timeout_seconds=dns_timeout_seconds
                                )
                            except AppError as exc:
                                err_code = (
                                    ErrorCode.SSRF_BLOCKED.value
                                    if exc.code == ErrorCode.SSRF_BLOCKED
                                    else ErrorCode.REDIRECT_REJECTED.value
                                )
                                return HttpResult(
                                    status="failed",
                                    method="GET",
                                    initial_url=validated_url.normalized_url,
                                    final_url=current_url,
                                    status_code=status_code,
                                    reason_phrase=reason_phrase,
                                    redirect_count=len(redirect_chain),
                                    redirect_chain=redirect_chain,
                                    duration_ms=None,
                                    error_code=err_code,
                                    error_message=f"Redirect rejected: {exc.message}",
                                )

                            current_url = next_validated.normalized_url
                            current_host = next_validated.hostname
                            current_ip = next_ip
                            continue

                        # Non-redirect final response: enforce bounded body size without storing body.
                        content_length_raw = response.headers.get("content-length")
                        if content_length_raw is not None:
                            try:
                                declared_size = int(content_length_raw)
                                if declared_size > max_response_bytes:
                                    return HttpResult(
                                        status="failed",
                                        method="GET",
                                        initial_url=validated_url.normalized_url,
                                        final_url=current_url,
                                        status_code=status_code,
                                        reason_phrase=reason_phrase,
                                        content_type=response.headers.get("content-type"),
                                        redirect_count=len(redirect_chain),
                                        redirect_chain=redirect_chain,
                                        duration_ms=None,
                                        error_code=ErrorCode.RESPONSE_TOO_LARGE.value,
                                        error_message=(
                                            f"Response Content-Length ({declared_size} bytes) exceeds limit "
                                            f"of {max_response_bytes} bytes."
                                        ),
                                    )
                            except ValueError:
                                pass

                        total_bytes = 0
                        async for chunk in response.aiter_bytes():
                            total_bytes += len(chunk)
                            if total_bytes > max_response_bytes:
                                return HttpResult(
                                    status="failed",
                                    method="GET",
                                    initial_url=validated_url.normalized_url,
                                    final_url=current_url,
                                    status_code=status_code,
                                    reason_phrase=reason_phrase,
                                    content_type=response.headers.get("content-type"),
                                    redirect_count=len(redirect_chain),
                                    redirect_chain=redirect_chain,
                                    duration_ms=None,
                                    error_code=ErrorCode.RESPONSE_TOO_LARGE.value,
                                    error_message=(
                                        f"Response body exceeded maximum allowed size of "
                                        f"{max_response_bytes} bytes."
                                    ),
                                )

                        sanitized_items: List[HttpHeaderItem] = sanitize_headers(decoded_headers)
                        content_type = response.headers.get("content-type")

                        # Break loop once final response has been streamed safely.
                        break

        return HttpResult(
            status="success",
            method="GET",
            initial_url=validated_url.normalized_url,
            final_url=current_url,
            status_code=status_code,
            reason_phrase=reason_phrase,
            content_type=content_type,
            response_size_bytes=total_bytes,
            redirect_count=len(redirect_chain),
            redirect_chain=redirect_chain,
            headers=sanitized_items,
            duration_ms=timer.duration_ms,
        )
    except Exception as exc:
        code, message = _classify_httpx_exception(exc)
        return HttpResult(
            status="failed",
            method="GET",
            initial_url=validated_url.normalized_url,
            final_url=current_url,
            redirect_count=len(redirect_chain),
            redirect_chain=redirect_chain,
            duration_ms=None,
            error_code=code.value,
            error_message=message,
        )
