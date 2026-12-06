"""Informational security response header inspection service."""

from typing import Dict, List, Optional, Sequence, Tuple

from app.schemas.response import HttpHeaderItem, SecurityHeaderCheck, SecurityResult

SECURITY_DISCLAIMER = (
    "Basic HTTP response header inspection only. Presence or absence of these headers "
    "does not prove a website is secure or vulnerable, and this check is not a complete security audit."
)


def _find_header_value(header_map: Dict[str, str], target_name: str) -> Optional[str]:
    return header_map.get(target_name.lower())


def _evaluate_hsts(value: Optional[str], is_https: bool) -> Tuple[str, Optional[str]]:
    if value is None:
        if not is_https:
            return (
                "missing",
                "HSTS applies to HTTPS origins; consider serving the site over HTTPS with Strict-Transport-Security.",
            )
        return (
            "missing",
            "Consider adding Strict-Transport-Security (for example: max-age=31536000; includeSubDomains).",
        )
    lowered = value.lower()
    if "max-age=0" in lowered:
        return (
            "warning",
            "max-age=0 disables HSTS caching; set a positive max-age duration if HTTPS enforcement is intended.",
        )
    if "max-age=" not in lowered:
        return (
            "warning",
            "HSTS header is present without a max-age directive.",
        )
    return ("present", None)


def _evaluate_csp(value: Optional[str]) -> Tuple[str, Optional[str]]:
    if value is None:
        return (
            "missing",
            "Consider defining a Content-Security-Policy tailored to your application's trusted resource origins.",
        )
    lowered = value.lower()
    if "unsafe-inline" in lowered or "unsafe-eval" in lowered:
        return (
            "warning",
            "Policy allows 'unsafe-inline' or 'unsafe-eval'; review whether nonces or hashes can tighten script execution.",
        )
    return ("present", None)


def _evaluate_xcto(value: Optional[str]) -> Tuple[str, Optional[str]]:
    if value is None:
        return (
            "missing",
            "Consider setting X-Content-Type-Options: nosniff to prevent MIME-type sniffing.",
        )
    if value.strip().lower() != "nosniff":
        return (
            "warning",
            "Unexpected value observed; standard configuration is 'nosniff'.",
        )
    return ("present", None)


def _evaluate_referrer(value: Optional[str]) -> Tuple[str, Optional[str]]:
    if value is None:
        return (
            "missing",
            "Consider setting Referrer-Policy (such as strict-origin-when-cross-origin) to control referrer leakage.",
        )
    if "unsafe-url" in value.lower():
        return (
            "warning",
            "Policy 'unsafe-url' sends full URLs on cross-origin requests; consider strict-origin-when-cross-origin.",
        )
    return ("present", None)


def _evaluate_permissions(value: Optional[str]) -> Tuple[str, Optional[str]]:
    if value is None:
        return (
            "missing",
            "Consider configuring Permissions-Policy to explicitly restrict unused browser features.",
        )
    return ("present", None)


def _evaluate_xfo(value: Optional[str]) -> Tuple[str, Optional[str]]:
    if value is None:
        return (
            "missing",
            "Consider setting X-Frame-Options (DENY or SAMEORIGIN) or CSP frame-ancestors to manage framing.",
        )
    upper = value.strip().upper()
    if upper not in {"DENY", "SAMEORIGIN"}:
        return (
            "warning",
            "Non-standard X-Frame-Options value observed; DENY or SAMEORIGIN (or CSP frame-ancestors) is recommended.",
        )
    return ("present", None)


def inspect_security_headers(
    headers: Sequence[HttpHeaderItem],
    final_url: Optional[str] = None,
) -> SecurityResult:
    """Inspect standard HTTP security response headers from a completed HTTP response."""
    header_map: Dict[str, str] = {}
    for item in headers:
        key = item.name.strip().lower()
        if key in header_map:
            header_map[key] = f"{header_map[key]}, {item.value}"
        else:
            header_map[key] = item.value

    is_https = (final_url or "").lower().startswith("https://")

    specs = [
        (
            "Strict-Transport-Security",
            "Instructs browsers to communicate with this origin only over HTTPS.",
            lambda v: _evaluate_hsts(v, is_https),
        ),
        (
            "Content-Security-Policy",
            "Restricts which scripts, styles, frames, and network endpoints the browser may load.",
            _evaluate_csp,
        ),
        (
            "X-Content-Type-Options",
            "Prevents browsers from MIME-sniffing responses away from the declared Content-Type.",
            _evaluate_xcto,
        ),
        (
            "Referrer-Policy",
            "Controls how much referrer URL information is shared when navigating to other origins.",
            _evaluate_referrer,
        ),
        (
            "Permissions-Policy",
            "Allows or restricts browser capabilities such as camera, microphone, and geolocation.",
            _evaluate_permissions,
        ),
        (
            "X-Frame-Options",
            "Controls whether the page can be embedded inside <frame>, <iframe>, or <object> elements.",
            _evaluate_xfo,
        ),
    ]

    checks: List[SecurityHeaderCheck] = []
    present_count = 0

    for name, explanation, evaluator in specs:
        val = _find_header_value(header_map, name)
        present = val is not None
        if present:
            present_count += 1
        status, recommendation = evaluator(val)
        checks.append(
            SecurityHeaderCheck(
                name=name,
                present=present,
                value=val,
                status=status,  # type: ignore[arg-type]
                explanation=explanation,
                recommendation=recommendation,
            )
        )

    return SecurityResult(
        checked=True,
        present_count=present_count,
        total_count=len(checks),
        headers=checks,
        disclaimer=SECURITY_DISCLAIMER,
    )
