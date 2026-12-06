from enum import Enum
from typing import Any, Optional


class ErrorCode(str, Enum):
    """Standardized error codes across network diagnostic stages and API responses."""

    INVALID_URL = "INVALID_URL"
    DNS_RESOLUTION_FAILED = "DNS_RESOLUTION_FAILED"
    TCP_CONNECTION_FAILED = "TCP_CONNECTION_FAILED"
    TCP_TIMEOUT = "TCP_TIMEOUT"
    TLS_HANDSHAKE_FAILED = "TLS_HANDSHAKE_FAILED"
    CERTIFICATE_VERIFICATION_FAILED = "CERTIFICATE_VERIFICATION_FAILED"
    HTTP_REQUEST_FAILED = "HTTP_REQUEST_FAILED"
    HTTP_TIMEOUT = "HTTP_TIMEOUT"
    REDIRECT_REJECTED = "REDIRECT_REJECTED"
    RESPONSE_TOO_LARGE = "RESPONSE_TOO_LARGE"
    SSRF_BLOCKED = "SSRF_BLOCKED"
    NOT_FOUND = "NOT_FOUND"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AppError(Exception):
    """Structured application exception mapped to safe API error payloads."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        status_code: int = 400,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
