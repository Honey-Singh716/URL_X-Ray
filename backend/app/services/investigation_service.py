"""Investigation orchestration service coordinating network stages and persistence."""

import asyncio
import time
import uuid
import weakref
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppError, ErrorCode
from app.models.investigation import Investigation
from app.schemas.response import (
    DeleteInvestigationResponse,
    DnsResult,
    HistoryListResponse,
    HttpResult,
    InvestigationResponse,
    InvestigationSummary,
    OverallStatus,
    SecurityResult,
    StageError,
    TcpResult,
    TimingResult,
    TlsResult,
)
from app.services.dns_service import resolve_dns
from app.services.http_service import inspect_http
from app.services.security_service import SECURITY_DISCLAIMER, inspect_security_headers
from app.services.tcp_service import check_tcp_connection
from app.services.timing_service import build_timing_result, elapsed_ms
from app.services.tls_service import inspect_tls
from app.utils.ip_validator import validate_resolved_ips
from app.utils.url_validator import validate_target_url

_LOOP_SEMAPHORES: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]" = (
    weakref.WeakKeyDictionary()
)


def _get_concurrency_semaphore(limit: int) -> asyncio.Semaphore:
    """Return a concurrency semaphore bound safely to the active event loop."""
    loop = asyncio.get_running_loop()
    sem = _LOOP_SEMAPHORES.get(loop)
    if sem is None:
        sem = asyncio.Semaphore(max(1, limit))
        _LOOP_SEMAPHORES[loop] = sem
    return sem


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _pick_target_ip(dns: DnsResult, validated_ips: List[str]) -> str:
    for ipv4 in dns.ipv4_addresses:
        if ipv4 in validated_ips:
            return ipv4
    return validated_ips[0]


def _skipped_tcp(port: int, reason: str) -> TcpResult:
    return TcpResult(
        target_ip=None,
        port=port,
        status="skipped",
        duration_ms=None,
        error_message=reason,
    )


def _skipped_tls(scheme: str, reason: str) -> TlsResult:
    if scheme == "http":
        return TlsResult(
            status="unavailable",
            verification_status="not_applicable",
            duration_ms=None,
            error_message="TLS is not applicable for plain HTTP targets.",
        )
    return TlsResult(
        status="skipped",
        verification_status="unavailable",
        duration_ms=None,
        error_message=reason,
    )


def _skipped_http(initial_url: str, reason: str) -> HttpResult:
    return HttpResult(
        status="skipped",
        method="GET",
        initial_url=initial_url,
        duration_ms=None,
        error_message=reason,
    )


def _skipped_security(reason: str) -> SecurityResult:
    return SecurityResult(
        checked=False,
        present_count=0,
        total_count=6,
        headers=[],
        disclaimer=SECURITY_DISCLAIMER,
        error_message=reason,
    )


def _record_error(
    stage_errors: List[StageError],
    stage: str,
    error_code: Optional[str],
    error_message: Optional[str],
) -> None:
    if error_code or error_message:
        stage_errors.append(
            StageError(
                stage=stage,  # type: ignore[arg-type]
                error_code=error_code or ErrorCode.INTERNAL_ERROR.value,
                error_message=error_message or f"{stage.upper()} stage failed.",
            )
        )


def _orm_to_response(row: Investigation) -> InvestigationResponse:
    return InvestigationResponse(
        id=row.id,
        original_url=row.original_url,
        normalized_url=row.normalized_url,
        hostname=row.hostname,
        created_at=_ensure_utc(row.created_at),
        overall_status=row.overall_status,  # type: ignore[arg-type]
        dns=DnsResult.model_validate(row.dns_result),
        tcp=TcpResult.model_validate(row.tcp_result),
        tls=TlsResult.model_validate(row.tls_result),
        http=HttpResult.model_validate(row.http_result),
        security=SecurityResult.model_validate(row.security_result),
        timing=TimingResult.model_validate(row.timing_result),
        stage_errors=[StageError.model_validate(err) for err in (row.stage_errors or [])],
    )


def _orm_to_summary(row: Investigation) -> InvestigationSummary:
    dns_data = row.dns_result or {}
    tcp_data = row.tcp_result or {}
    http_data = row.http_result or {}
    timing_data = row.timing_result or {}

    ipv4_list = dns_data.get("ipv4_addresses") or []
    ipv6_list = dns_data.get("ipv6_addresses") or []
    primary_ip = tcp_data.get("target_ip") or (
        ipv4_list[0] if ipv4_list else (ipv6_list[0] if ipv6_list else None)
    )

    return InvestigationSummary(
        id=row.id,
        original_url=row.original_url,
        normalized_url=row.normalized_url,
        hostname=row.hostname,
        created_at=_ensure_utc(row.created_at),
        overall_status=row.overall_status,  # type: ignore[arg-type]
        http_status_code=row.http_status_code,
        total_duration_ms=row.total_duration_ms,
        dns_ms=timing_data.get("dns_ms"),
        tcp_ms=timing_data.get("tcp_ms"),
        tls_ms=timing_data.get("tls_ms"),
        http_ms=timing_data.get("http_ms"),
        redirect_count=int(http_data.get("redirect_count") or 0),
        primary_ip=primary_ip,
    )


async def run_investigation(
    raw_url: str,
    settings: Settings,
    db: AsyncSession,
    ca_file: Optional[str] = None,
) -> InvestigationResponse:
    """Validate URL, run staged diagnostics preserving partial results, and persist to DB."""
    validated = validate_target_url(raw_url, allowed_ports=settings.allowed_ports)

    semaphore = _get_concurrency_semaphore(settings.max_concurrent_investigations)
    async with semaphore:
        total_start = time.perf_counter()
        stage_errors: List[StageError] = []

        # Stage 1: DNS resolution
        dns = await resolve_dns(
            validated.hostname,
            port=validated.port,
            timeout_seconds=settings.dns_timeout_seconds,
        )

        tcp: TcpResult
        tls: TlsResult
        http: HttpResult
        security: SecurityResult
        overall_status: OverallStatus

        if dns.status == "failed":
            _record_error(stage_errors, "dns", dns.error_code, dns.error_message)
            reason = "Skipped because DNS resolution failed."
            tcp = _skipped_tcp(validated.port, reason)
            tls = _skipped_tls(validated.scheme, reason)
            http = _skipped_http(validated.normalized_url, reason)
            security = _skipped_security(reason)
            overall_status = "failed"
        else:
            # Stage 2: SSRF validation on all resolved IPs before any TCP/TLS/HTTP connection
            all_ips = [*dns.ipv4_addresses, *dns.ipv6_addresses]
            validated_ips = validate_resolved_ips(all_ips)
            target_ip = _pick_target_ip(dns, validated_ips)

            # Stage 3: TCP connection
            tcp = await check_tcp_connection(
                target_ip=target_ip,
                port=validated.port,
                timeout_seconds=settings.tcp_timeout_seconds,
            )

            if tcp.status == "failed":
                _record_error(stage_errors, "tcp", tcp.error_code, tcp.error_message)
                reason = "Skipped because TCP connection failed."
                tls = _skipped_tls(validated.scheme, reason)
                http = _skipped_http(validated.normalized_url, reason)
                security = _skipped_security(reason)
                # If DNS actually resolved a hostname, partial results exist;
                # if target was an IP literal (DNS skipped) and TCP failed, no stage succeeded.
                overall_status = "partially_completed" if dns.status == "success" else "failed"
            else:
                # Stage 4: TLS handshake (HTTPS only)
                if validated.scheme == "https":
                    tls = await inspect_tls(
                        hostname=validated.hostname,
                        target_ip=target_ip,
                        port=validated.port,
                        timeout_seconds=settings.tls_timeout_seconds,
                        ca_file=ca_file,
                    )
                else:
                    tls = TlsResult(
                        status="unavailable",
                        verification_status="not_applicable",
                        duration_ms=None,
                        error_message="TLS is not applicable for plain HTTP targets.",
                    )

                if validated.scheme == "https" and tls.status == "failed":
                    _record_error(stage_errors, "tls", tls.error_code, tls.error_message)
                    reason = "Skipped because TLS handshake or certificate verification failed."
                    http = _skipped_http(validated.normalized_url, reason)
                    security = _skipped_security(reason)
                    overall_status = "partially_completed"
                else:
                    # Stage 5: HTTP request (with IP pinning & redirect hop SSRF checks)
                    http = await inspect_http(
                        validated_url=validated,
                        pinned_ip=target_ip,
                        http_timeout_seconds=settings.http_timeout_seconds,
                        dns_timeout_seconds=settings.dns_timeout_seconds,
                        max_redirects=settings.max_redirects,
                        max_response_bytes=settings.max_response_bytes,
                        allowed_ports=settings.allowed_ports,
                        ca_file=ca_file,
                    )

                    if http.status == "failed":
                        _record_error(stage_errors, "http", http.error_code, http.error_message)
                        security = _skipped_security(
                            "HTTP request did not complete; security headers unavailable."
                        )
                        overall_status = "partially_completed"
                    else:
                        # Stage 6: Security header inspection
                        security = inspect_security_headers(
                            http.headers, final_url=http.final_url
                        )
                        overall_status = "completed"

        total_ms = elapsed_ms(total_start, time.perf_counter())
        timing = build_timing_result(dns=dns, tcp=tcp, tls=tls, http=http, total_ms=total_ms)

        record = Investigation(
            id=str(uuid.uuid4()),
            original_url=validated.original_url,
            normalized_url=validated.normalized_url,
            hostname=validated.hostname,
            created_at=datetime.now(timezone.utc),
            overall_status=overall_status,
            http_status_code=http.status_code,
            total_duration_ms=total_ms,
            dns_result=dns.model_dump(mode="json"),
            tcp_result=tcp.model_dump(mode="json"),
            tls_result=tls.model_dump(mode="json"),
            http_result=http.model_dump(mode="json"),
            security_result=security.model_dump(mode="json"),
            timing_result=timing.model_dump(mode="json"),
            stage_errors=[err.model_dump(mode="json") for err in stage_errors],
        )

        db.add(record)
        await db.commit()
        await db.refresh(record)

        return _orm_to_response(record)


async def list_investigations(
    db: AsyncSession,
    search: Optional[str] = None,
    status: Optional[str] = None,
    sort: str = "newest",
    limit: int = 20,
    offset: int = 0,
) -> HistoryListResponse:
    """List saved investigations with domain search, status filtering, sorting, and pagination."""
    base_query = select(Investigation)
    count_query = select(func.count()).select_from(Investigation)

    if search and search.strip():
        pattern = f"%{search.strip().lower()}%"
        base_query = base_query.where(func.lower(Investigation.hostname).like(pattern))
        count_query = count_query.where(func.lower(Investigation.hostname).like(pattern))

    if status and status.strip():
        normalized_status = status.strip().lower()
        base_query = base_query.where(Investigation.overall_status == normalized_status)
        count_query = count_query.where(Investigation.overall_status == normalized_status)

    order_clause = (
        Investigation.created_at.asc() if sort == "oldest" else Investigation.created_at.desc()
    )
    rows_result = await db.execute(
        base_query.order_by(order_clause).offset(offset).limit(limit)
    )
    rows = rows_result.scalars().all()

    total_result = await db.execute(count_query)
    total = int(total_result.scalar_one() or 0)

    return HistoryListResponse(
        items=[_orm_to_summary(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


async def get_investigation_by_id(
    db: AsyncSession,
    investigation_id: str,
) -> InvestigationResponse:
    """Retrieve a single saved investigation or raise 404 AppError."""
    result = await db.execute(select(Investigation).where(Investigation.id == investigation_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise AppError(
            code=ErrorCode.NOT_FOUND,
            message=f"Investigation '{investigation_id}' was not found.",
            status_code=404,
        )
    return _orm_to_response(row)


async def delete_investigation_by_id(
    db: AsyncSession,
    investigation_id: str,
) -> DeleteInvestigationResponse:
    """Delete a saved investigation record or raise 404 AppError."""
    result = await db.execute(select(Investigation).where(Investigation.id == investigation_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise AppError(
            code=ErrorCode.NOT_FOUND,
            message=f"Investigation '{investigation_id}' was not found.",
            status_code=404,
        )
    await db.delete(row)
    await db.commit()
    return DeleteInvestigationResponse(deleted=True, id=investigation_id)


async def rerun_investigation_by_id(
    db: AsyncSession,
    investigation_id: str,
    settings: Settings,
    ca_file: Optional[str] = None,
) -> InvestigationResponse:
    """Re-run an existing investigation's original URL under current validation/SSRF rules."""
    existing = await get_investigation_by_id(db, investigation_id)
    return await run_investigation(
        raw_url=existing.original_url,
        settings=settings,
        db=db,
        ca_file=ca_file,
    )
