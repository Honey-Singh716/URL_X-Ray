import pytest

from app.core.exceptions import AppError, ErrorCode
from app.utils.ip_validator import validate_ip_address, validate_resolved_ips
from app.utils.url_validator import validate_target_url


def test_valid_http_and_https_urls() -> None:
    res_http = validate_target_url("HTTP://Example.COM/path?a=1")
    assert res_http.scheme == "http"
    assert res_http.hostname == "example.com"
    assert res_http.port == 80
    assert res_http.normalized_url == "http://example.com/path?a=1"

    res_https = validate_target_url("https://github.com")
    assert res_https.scheme == "https"
    assert res_https.hostname == "github.com"
    assert res_https.port == 443
    assert res_https.normalized_url == "https://github.com/"

    res_public_ip = validate_target_url("https://1.1.1.1/dns-query")
    assert res_public_ip.is_ip_literal is True
    assert res_public_ip.hostname == "1.1.1.1"


@pytest.mark.parametrize(
    "bad_url",
    [
        "ftp://example.com",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "ws://example.com",
    ],
)
def test_invalid_scheme_rejected(bad_url: str) -> None:
    with pytest.raises(AppError) as exc_info:
        validate_target_url(bad_url)
    assert exc_info.value.code == ErrorCode.INVALID_URL


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "http://",
        "https:///only-path",
        "https://user:pass@example.com",
        "https://-invalid.example.com",
        "https://bad host.example.com",
        "https://intranet",
        "http://0177.0.0.1",
        "http://0x7f.0.0.1",
    ],
)
def test_malformed_or_invalid_hostname_rejected(bad_url: str) -> None:
    with pytest.raises(AppError) as exc_info:
        validate_target_url(bad_url)
    assert exc_info.value.code == ErrorCode.INVALID_URL


@pytest.mark.parametrize(
    "bad_url",
    [
        "https://example.com:8443",
        "http://example.com:8080",
        "http://example.com:22",
    ],
)
def test_unsupported_port_rejected(bad_url: str) -> None:
    with pytest.raises(AppError) as exc_info:
        validate_target_url(bad_url)
    assert exc_info.value.code == ErrorCode.INVALID_URL


@pytest.mark.parametrize(
    "ssrf_url",
    [
        "http://localhost",
        "http://sub.localhost/admin",
        "http://printer.local",
        "http://service.internal",
        "http://127.0.0.1",
        "http://10.0.0.1",
        "http://172.16.0.5",
        "http://192.168.1.1",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://100.100.100.200/latest/meta-data/",
        "http://0.0.0.0",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://[fe80::1]/",
        "http://[fd00:ec2::254]/",
    ],
)
def test_ssrf_targets_rejected(ssrf_url: str) -> None:
    with pytest.raises(AppError) as exc_info:
        validate_target_url(ssrf_url)
    assert exc_info.value.code == ErrorCode.SSRF_BLOCKED


def test_ip_validator_rejects_scoped_and_mixed_ips() -> None:
    with pytest.raises(AppError) as exc_info:
        validate_ip_address("fe80::1%eth0")
    assert exc_info.value.code == ErrorCode.SSRF_BLOCKED

    with pytest.raises(AppError) as exc_mixed:
        validate_resolved_ips(["93.184.216.34", "10.0.0.5"])
    assert exc_mixed.value.code == ErrorCode.SSRF_BLOCKED

    assert validate_resolved_ips(["93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"]) == [
        "93.184.216.34",
        "2606:2800:220:1:248:1893:25c8:1946",
    ]
