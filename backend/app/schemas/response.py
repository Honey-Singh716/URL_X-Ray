from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response model for backend health check."""

    status: str = Field(..., description="Overall service status, e.g. 'ok'")
    service: str = Field(..., description="Service name")
    version: str = Field(..., description="Service version")
    environment: str = Field(..., description="Runtime environment")
    timestamp: datetime = Field(..., description="Current UTC timestamp")


class ErrorResponse(BaseModel):
    """Standardized API error payload."""

    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable error message")
    details: Optional[Dict[str, Any]] = Field(
        default=None, description="Optional non-sensitive details"
    )


StageStatus = Literal["success", "failed", "skipped", "unavailable"]
OverallStatus = Literal["completed", "partially_completed", "failed"]


class DnsResult(BaseModel):
    """DNS resolution stage diagnostic output."""

    hostname: str
    ipv4_addresses: List[str] = Field(default_factory=list)
    ipv6_addresses: List[str] = Field(default_factory=list)
    duration_ms: Optional[float] = None
    status: StageStatus
    error_code: Optional[str] = None
    error_message: Optional[str] = None


class TcpResult(BaseModel):
    """TCP connection stage diagnostic output."""

    target_ip: Optional[str] = None
    port: Optional[int] = None
    status: StageStatus
    duration_ms: Optional[float] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None


class TlsResult(BaseModel):
    """TLS handshake and certificate inspection diagnostic output."""

    status: StageStatus
    tls_version: Optional[str] = None
    cipher_suite: Optional[str] = None
    cipher_bits: Optional[int] = None
    subject: Optional[str] = None
    issuer: Optional[str] = None
    valid_from: Optional[str] = None
    valid_until: Optional[str] = None
    san_names: List[str] = Field(default_factory=list)
    verification_status: Literal["verified", "failed", "not_applicable", "unavailable"] = (
        "unavailable"
    )
    duration_ms: Optional[float] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None


class RedirectHop(BaseModel):
    """Single redirect hop recorded during HTTP inspection."""

    url: str
    status_code: int
    location: str
    resolved_ip: Optional[str] = None


class HttpHeaderItem(BaseModel):
    """Sanitized HTTP response header entry."""

    name: str
    value: str
    redacted: bool = False
    description: Optional[str] = None


class HttpResult(BaseModel):
    """HTTP request and response diagnostic output."""

    status: StageStatus
    method: str = "GET"
    initial_url: Optional[str] = None
    final_url: Optional[str] = None
    status_code: Optional[int] = None
    reason_phrase: Optional[str] = None
    content_type: Optional[str] = None
    response_size_bytes: Optional[int] = None
    redirect_count: int = 0
    redirect_chain: List[RedirectHop] = Field(default_factory=list)
    headers: List[HttpHeaderItem] = Field(default_factory=list)
    duration_ms: Optional[float] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None


class SecurityHeaderCheck(BaseModel):
    """Inspection result for a single HTTP security response header."""

    name: str
    present: bool
    value: Optional[str] = None
    status: Literal["present", "warning", "missing"]
    explanation: str
    recommendation: Optional[str] = None


class SecurityResult(BaseModel):
    """Informational HTTP security response header inspection summary."""

    checked: bool
    present_count: int = 0
    total_count: int = 6
    headers: List[SecurityHeaderCheck] = Field(default_factory=list)
    disclaimer: str
    error_message: Optional[str] = None


class TimingStage(BaseModel):
    """Independent monotonic timing measurement for a single diagnostic stage."""

    stage: Literal["dns", "tcp", "tls", "http"]
    label: str
    duration_ms: Optional[float] = None
    status: StageStatus
    included_scope: str
    unavailable_reason: Optional[str] = None


class TimingResult(BaseModel):
    """Aggregated stage timing breakdown collected using monotonic clocks."""

    dns_ms: Optional[float] = None
    tcp_ms: Optional[float] = None
    tls_ms: Optional[float] = None
    http_ms: Optional[float] = None
    total_ms: Optional[float] = None
    stages: List[TimingStage] = Field(default_factory=list)
    methodology: str


class StageError(BaseModel):
    """Structured stage-level error information preserved across partial results."""

    stage: Literal["dns", "tcp", "tls", "http", "security"]
    error_code: str
    error_message: str


class InvestigationResponse(BaseModel):
    """Complete investigation result returned by investigate, detail, and rerun endpoints."""

    id: str
    original_url: str
    normalized_url: str
    hostname: str
    created_at: datetime
    overall_status: OverallStatus
    dns: DnsResult
    tcp: TcpResult
    tls: TlsResult
    http: HttpResult
    security: SecurityResult
    timing: TimingResult
    stage_errors: List[StageError] = Field(default_factory=list)


class InvestigationSummary(BaseModel):
    """Compact investigation summary for history lists and dashboard previews."""

    id: str
    original_url: str
    normalized_url: str
    hostname: str
    created_at: datetime
    overall_status: OverallStatus
    http_status_code: Optional[int] = None
    total_duration_ms: Optional[float] = None
    dns_ms: Optional[float] = None
    tcp_ms: Optional[float] = None
    tls_ms: Optional[float] = None
    http_ms: Optional[float] = None
    redirect_count: int = 0
    primary_ip: Optional[str] = None


class HistoryListResponse(BaseModel):
    """Paginated investigation history list."""

    items: List[InvestigationSummary]
    total: int
    limit: int
    offset: int


class DeleteInvestigationResponse(BaseModel):
    """Confirmation payload after deleting an investigation record."""

    deleted: bool
    id: str
