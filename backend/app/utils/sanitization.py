"""Header and payload sanitization utilities to prevent credential or secret exposure."""

from typing import Dict, Iterable, List, Optional, Tuple

from app.core.security import SENSITIVE_HEADER_NAMES
from app.schemas.response import HttpHeaderItem

MAX_HEADER_VALUE_LENGTH = 2048
MAX_STORED_HEADERS = 100

_SENSITIVE_SUBSTRINGS = (
    "cookie",
    "authorization",
    "api-key",
    "apikey",
    "auth-token",
    "secret",
    "password",
    "credential",
    "session-id",
    "csrf",
    "xsrf",
)

HEADER_DESCRIPTIONS: Dict[str, str] = {
    "cache-control": "Directives for caching mechanisms in browsers and shared proxies.",
    "content-encoding": "Compression algorithm applied to the response payload.",
    "content-length": "Declared byte length of the response body.",
    "content-security-policy": "Restricts allowed sources for scripts, styles, and other resources.",
    "content-type": "Media type and character encoding of the returned resource.",
    "date": "Origin server timestamp when the response was generated.",
    "etag": "Opaque validator used for conditional caching requests.",
    "expires": "Legacy HTTP date/time after which the response is considered stale.",
    "location": "Target URL for HTTP redirects or newly created resources.",
    "permissions-policy": "Controls browser features and APIs available to the page.",
    "referrer-policy": "Controls how much referrer information is sent with requests.",
    "server": "Software or proxy identifier reported by the origin.",
    "set-cookie": "Sensitive session or tracking cookie directive (redacted).",
    "strict-transport-security": "Instructs browsers to enforce HTTPS for future connections.",
    "vary": "Request headers that determine whether a cached response may be reused.",
    "x-content-type-options": "Prevents MIME-type sniffing when set to 'nosniff'.",
    "x-frame-options": "Controls whether the response may be embedded inside frames.",
    "x-powered-by": "Non-standard header indicating server framework or runtime.",
}


def is_sensitive_header(header_name: str) -> bool:
    """Return True if a header name may carry credentials, cookies, or secrets."""
    lowered = header_name.strip().lower()
    if lowered in SENSITIVE_HEADER_NAMES:
        return True
    return any(token in lowered for token in _SENSITIVE_SUBSTRINGS)


def _clean_text(value: str, max_length: int = MAX_HEADER_VALUE_LENGTH) -> str:
    cleaned = value.replace("\r", " ").replace("\n", " ").replace("\x00", "").strip()
    if len(cleaned) > max_length:
        return f"{cleaned[:max_length]}... [truncated]"
    return cleaned


def sanitize_headers(raw_headers: Iterable[Tuple[str, str]]) -> List[HttpHeaderItem]:
    """Sanitize and redact HTTP headers before returning or persisting them."""
    items: List[HttpHeaderItem] = []

    for raw_name, raw_value in raw_headers:
        if len(items) >= MAX_STORED_HEADERS:
            break

        name = _clean_text(str(raw_name), max_length=256)
        if not name:
            continue

        lowered = name.lower()
        redacted = is_sensitive_header(lowered)
        value = "[REDACTED]" if redacted else _clean_text(str(raw_value))
        description: Optional[str] = HEADER_DESCRIPTIONS.get(lowered)

        items.append(
            HttpHeaderItem(
                name=name,
                value=value,
                redacted=redacted,
                description=description,
            )
        )

    return items
