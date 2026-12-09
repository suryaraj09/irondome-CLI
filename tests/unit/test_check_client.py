"""HttpChecker and probe_health against a mock transport: no network, no real key."""

import json

import httpx
import pytest

from irondome_cli import check_client
from irondome_cli.check_client import HttpChecker, probe_health
from irondome_cli.email_check import CheckError, CheckResult
from irondome_cli.health import ProbeError
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret

KEY = "dome_acct_v1.payload.signature"
EMAIL = "someone@example.com"
GOOD = {"provider": "gmail", "valid": True, "disposable": False, "reason": "not_listed"}


def reply(status=200, body=None, headers=None):
    payload = json.dumps(GOOD if body is None else body).encode()
    merged = {"content-type": "application/json", "x-request-id": "req-1",
              "x-detector-base-version": "v9", **(headers or {})}
    return httpx.Response(status, content=payload, headers=merged)


def checker(handler, **kwargs):
    return HttpChecker(Secret(KEY), transport=httpx.MockTransport(handler), **kwargs)


def failure(handler, email=EMAIL):
    with pytest.raises(CheckError) as info:
        checker(handler).check(email)
    return info.value


def test_success_sends_one_authenticated_post_and_maps_the_result():
    seen = []

    def handler(request):
        seen.append(request)
        return reply()

    result = checker(handler).check(EMAIL)
    assert result == CheckResult("gmail", True, False, "not_listed", "req-1", "v9")
    (request,) = seen
    assert request.method == "POST" and request.url == "https://api.irondome.dev/v1/check"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert json.loads(request.content) == {"email": EMAIL}


def test_disposable_result():
    body = {**GOOD, "disposable": True, "reason": "blocked_domain", "provider": "custom"}
    assert checker(lambda r: reply(body=body)).check(EMAIL).disposable is True


@pytest.mark.parametrize(
    "body",
    [
        {**GOOD, "provider": "other"},
        {**GOOD, "reason": "nope"},
        {**GOOD, "valid": False},
        {**GOOD, "disposable": "no"},
        {**GOOD, "disposable": True},  # contradicts reason not_listed
        [],
    ],
)
def test_malformed_success_is_an_api_failure(body):
    assert failure(lambda r: reply(body=body)).code == ExitCode.API_FAILURE


@pytest.mark.parametrize(
    ("status", "code", "expected"),
    [
        (401, "invalid_api_key", ExitCode.AUTH_FAILURE),
        (401, "invalid_authorization", ExitCode.AUTH_FAILURE),
        (401, "some_future_code", ExitCode.AUTH_FAILURE),
        (403, "insufficient_scope", ExitCode.AUTH_FAILURE),
        (429, "monthly_quota_exceeded", ExitCode.RATE_LIMITED),
        (429, "", ExitCode.RATE_LIMITED),
        (400, "invalid_email", ExitCode.INVALID_INPUT),
        (422, "", ExitCode.INVALID_INPUT),
        (500, "internal_error", ExitCode.API_FAILURE),
        (404, "not_found", ExitCode.API_FAILURE),
    ],
)
def test_error_statuses_map_to_exit_codes(status, code, expected):
    error = failure(lambda r: reply(status, {"error": {"code": code}}))
    assert error.code == expected


def test_retry_after_is_reported_for_rate_limits_and_unavailable():
    limited = failure(lambda r: reply(429, {"error": {"code": "x"}}, {"retry-after": "30"}))
    assert limited.code == ExitCode.RATE_LIMITED and "30 seconds" in limited.message
    down = failure(lambda r: reply(503, {"error": {"code": "service_unavailable"}},
                                   {"retry-after": "7"}))
    assert down.code == ExitCode.RATE_LIMITED and "7 seconds" in down.message
    plain = failure(lambda r: reply(503, {"error": {"code": "x"}}))
    assert plain.code == ExitCode.API_FAILURE


def test_a_non_json_error_body_is_still_mapped_by_status():
    error = failure(lambda r: httpx.Response(401, content=b"<html>nope</html>"))
    assert error.code == ExitCode.AUTH_FAILURE


def test_redirects_are_never_followed_and_the_key_goes_nowhere_else():
    hosts = []

    def handler(request):
        hosts.append(request.url.host)
        return httpx.Response(302, headers={"location": "https://evil.example.net/v1/check"})

    error = failure(handler)
    assert hosts == ["api.irondome.dev"]
    assert error.code == ExitCode.API_FAILURE


def test_transport_errors_and_timeouts_are_fixed_messages():
    def refuse(request):
        raise httpx.ConnectError(f"boom {KEY} {EMAIL}")

    def slow(request):
        raise httpx.ReadTimeout("slow")

    for handler, text in ((refuse, "Could not reach"), (slow, "timed out")):
        error = failure(handler)
        assert error.code == ExitCode.API_FAILURE and text in error.message
        assert KEY not in error.message and EMAIL not in error.message


def test_oversized_response_is_rejected():
    big = b" " * (check_client.MAX_RESPONSE_BYTES + 1)
    error = failure(lambda r: httpx.Response(200, content=big,
                                             headers={"content-type": "application/json"}))
    assert "too large" in error.message


def test_a_slow_drip_hits_the_total_deadline(monkeypatch):
    def handler(request):
        return httpx.Response(200, content=(b" " for _ in range(50)),
                              headers={"content-type": "application/json"})

    ticks = iter(range(0, 10_000, 100))
    monkeypatch.setattr(check_client.time, "monotonic", lambda: next(ticks))
    assert "timed out" in failure(handler).message


def test_malformed_keys_and_emails_are_rejected_before_any_request():
    for bad in ("has space", "", "café", "x" * 4097):
        with pytest.raises(CheckError) as info:
            HttpChecker(Secret(bad))
        assert info.value.code == ExitCode.AUTH_FAILURE
        assert bad not in info.value.message or bad == ""
    calls = []
    error = failure(lambda r: calls.append(r) or reply(), email="a" * 2000)
    assert error.code == ExitCode.INVALID_INPUT and calls == []
    assert failure(lambda r: reply(), email="bad\ud800@example.com").code == ExitCode.INVALID_INPUT


def test_bad_timeout_is_invalid_input():
    for bad in (0, -1, float("nan"), float("inf")):
        with pytest.raises(CheckError) as info:
            checker(lambda r: reply()).check(EMAIL, timeout=bad)
        assert info.value.code == ExitCode.INVALID_INPUT


def test_repr_never_shows_the_key():
    assert KEY not in repr(checker(lambda r: reply()))


def test_probe_sends_no_credentials_and_succeeds():
    seen = []

    def handler(request):
        seen.append(request)
        return reply(body={"status": "ok"})

    probe_health(2.0, transport=httpx.MockTransport(handler))
    (request,) = seen
    assert request.method == "GET" and request.url.path == "/healthz"
    assert "authorization" not in request.headers


@pytest.mark.parametrize(
    ("handler", "text"),
    [
        (lambda r: reply(body={"status": "degraded"}), "unexpected"),
        (lambda r: reply(500, {"status": "ok"}), "unexpected"),
        (lambda r: (_ for _ in ()).throw(httpx.ConnectError("x")), "Could not reach"),
        (lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("x")), "timed out"),
    ],
)
def test_probe_failures_use_fixed_text(handler, text):
    with pytest.raises(ProbeError) as info:
        probe_health(2.0, transport=httpx.MockTransport(handler))
    assert text in str(info.value)
