"""TCP connection establishment diagnostic service."""

import asyncio
import socket
from typing import Optional

from app.core.exceptions import AppError, ErrorCode
from app.schemas.response import TcpResult
from app.services.timing_service import MonotonicTimer
from app.utils.ip_validator import validate_ip_address


def _blocking_tcp_connect(target_ip: str, port: int, timeout_seconds: float) -> Optional[float]:
    """Open a TCP connection directly to `target_ip:port` and measure handshake time."""
    timer = MonotonicTimer()
    sock: Optional[socket.socket] = None
    try:
        with timer:
            sock = socket.create_connection((target_ip, port), timeout=timeout_seconds)
        return timer.duration_ms
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


async def check_tcp_connection(
    target_ip: str,
    port: int,
    timeout_seconds: float = 5.0,
) -> TcpResult:
    """Establish a bounded TCP connection directly to a validated destination IP."""
    try:
        validated_ip = str(validate_ip_address(target_ip))
    except AppError as exc:
        return TcpResult(
            target_ip=target_ip,
            port=port,
            status="failed",
            duration_ms=None,
            error_code=exc.code.value,
            error_message=exc.message,
        )

    try:
        duration_ms = await asyncio.wait_for(
            asyncio.to_thread(_blocking_tcp_connect, validated_ip, port, timeout_seconds),
            timeout=timeout_seconds + 0.5,
        )
        return TcpResult(
            target_ip=validated_ip,
            port=port,
            status="success",
            duration_ms=duration_ms,
        )
    except (asyncio.TimeoutError, socket.timeout, TimeoutError):
        return TcpResult(
            target_ip=validated_ip,
            port=port,
            status="failed",
            duration_ms=None,
            error_code=ErrorCode.TCP_TIMEOUT.value,
            error_message=f"TCP connection to {validated_ip}:{port} timed out after {timeout_seconds:.1f}s.",
        )
    except ConnectionRefusedError:
        return TcpResult(
            target_ip=validated_ip,
            port=port,
            status="failed",
            duration_ms=None,
            error_code=ErrorCode.TCP_CONNECTION_FAILED.value,
            error_message=f"TCP connection to {validated_ip}:{port} was refused.",
        )
    except OSError as exc:
        return TcpResult(
            target_ip=validated_ip,
            port=port,
            status="failed",
            duration_ms=None,
            error_code=ErrorCode.TCP_CONNECTION_FAILED.value,
            error_message=f"TCP connection failed ({validated_ip}:{port}): {exc.strerror or str(exc)}.",
        )
