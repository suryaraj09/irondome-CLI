import httpx
import pytest

from irondome_cli.account_client import (
    DeviceFlowError,
    HttpAccountClient,
    UncertainError,
    validate_app_url,
    validate_key_id,
)
from irondome_cli.email_check import CheckError
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret

APP = "https://app.example.com"
TOKEN = "tok_SECRET_abc123"
LOGIN = "irondome-cli login"


_DEFAULT = object()


def client_for(handler, app: str = APP, token=_DEFAULT):
    token = Secret(TOKEN) if token is _DEFAULT else token
    return HttpAccountClient(app, token, transport=httpx.MockTransport(handler))


def reply(status: int, body: dict | None = None):
    return lambda request: httpx.Response(status, json=body if body is not None else {})


@pytest.mark.parametrize(
    "url", ["http://app.example.com", "ftp://x.com", "app.example.com", "https://", "https://u:p@x.com",
            "https://x.com?a=1", "http://localhost.evil.com", "https://x.com:notaport"]
)
def test_app_url_rejects_unsafe(url: str):
    with pytest.raises(CheckError) as error:
        validate_app_url(url)
    assert error.value.code == ExitCode.INVALID_INPUT


@pytest.mark.parametrize(
    "url", ["https://app.example.com/", "http://localhost:3000", "https://app.example.com"]
)
def test_app_url_accepts_https_and_localhost(url: str):
    assert validate_app_url(url) == url.rstrip("/")


def test_key_id_validation():
    assert validate_key_id("a" * 32) == "a" * 32
    for bad in ["A" * 32, "a" * 31, "../me", "a" * 32 + "/x"]:
        with pytest.raises(CheckError):
            validate_key_id(bad)


def test_bearer_header_and_no_token_for_device_code():
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"user": {}})

    client_for(handler).me()
    assert seen[0].headers["authorization"] == f"Bearer {TOKEN}"
    assert str(seen[0].url) == f"{APP}/api/me"
    client_for(handler, token=None).request_device_code()
    assert "authorization" not in seen[1].headers
    assert seen[1].content == b'{"client_id":"irondome-cli"}'


def test_usage_period_and_key_calls():
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={})

    c = client_for(handler)
    c.usage("2026-01")
    c.usage()
    c.create_key("ci", 30)
    c.revoke_key("a" * 32)
    c.sign_out()
    assert seen[0].url.params["period"] == "2026-01"
    assert "period" not in seen[1].url.params
    assert seen[2].content == b'{"name":"ci","expires_in_days":30}'
    assert (seen[3].method, seen[3].url.path) == ("DELETE", f"/api/keys/{'a' * 32}")
    assert seen[4].content == b"{}"


def test_redirect_to_another_host_is_not_followed():
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return httpx.Response(302, headers={"location": "https://evil.example.net/steal"})

    with pytest.raises(CheckError) as error:
        client_for(handler).me()
    assert error.value.code == ExitCode.API_FAILURE
    assert [r.url.host for r in seen] == ["app.example.com"]


@pytest.mark.parametrize(
    ("status", "body", "code", "text"),
    [
        (401, {"error": {"code": "unauthorized"}}, ExitCode.AUTH_FAILURE, LOGIN),
        (403, {"error": {"code": "reauthentication_required"}}, ExitCode.AUTH_FAILURE,
         LOGIN),
        (403, {"error": {"code": "token_scope_insufficient"}}, ExitCode.AUTH_FAILURE,
         LOGIN),
        (403, {"error": {"code": "email_not_verified"}}, ExitCode.AUTH_FAILURE,
         "Verify your email"),
        (404, {"error": {"code": "not_found"}}, ExitCode.INVALID_INPUT, "Not found"),
        (409, {"error": {"code": "key_limit_reached"}}, ExitCode.INVALID_INPUT, "limit"),
        (409, {"error": {"code": "account_changed"}}, ExitCode.API_FAILURE, "changed"),
        (429, {"error": {"code": "rate_limited"}}, ExitCode.RATE_LIMITED, "Rate limited"),
        (400, {"error": {"code": "invalid_period"}}, ExitCode.INVALID_INPUT, "invalid"),
        (422, {"error": {"code": "free_history_unavailable"}}, ExitCode.INVALID_INPUT, "plan"),
        (503, {"error": {"code": "usage_unavailable"}}, ExitCode.API_FAILURE, "failed"),
        (500, None, ExitCode.API_FAILURE, "failed"),
    ],
)
def test_error_mapping_uses_fixed_messages(status, body, code, text):
    secret_body = dict(body or {}, detail=f"leak {TOKEN} me@example.com")
    with pytest.raises(CheckError) as error:
        client_for(reply(status, secret_body)).me()
    assert error.value.code == code
    assert text in error.value.message
    assert TOKEN not in error.value.message and "@" not in error.value.message


def test_server_error_timeout_and_network_are_uncertain():
    def boom(request):
        raise httpx.ConnectError("down")

    def slow(request):
        raise httpx.ReadTimeout("slow")

    for handler in (reply(503), boom, slow):
        with pytest.raises(UncertainError) as error:
            client_for(handler).create_key("x")
        assert error.value.code == ExitCode.API_FAILURE


def test_oversized_response_is_rejected():
    def handler(request):
        return httpx.Response(200, content=b"x" * (70 * 1024))

    with pytest.raises(CheckError, match="too large"):
        client_for(handler).me()


def test_non_json_success_is_empty_not_a_crash():
    assert client_for(lambda r: httpx.Response(200, content=b"<html>")).me() == {}


@pytest.mark.parametrize(
    "code", ["authorization_pending", "slow_down", "expired_token", "access_denied"]
)
def test_poll_device_errors(code):
    with pytest.raises(DeviceFlowError) as error:
        client_for(reply(400, {"error": {"code": code}}), token=None).poll_device_token("d")
    assert error.value.code == code


def test_poll_success_returns_grant():
    grant = client_for(reply(200, {"access_token": "t"}), token=None).poll_device_token("d")
    assert grant == {"access_token": "t"}


def test_revoke_rejects_a_bad_id_without_a_request():
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={})

    for bad in ["../me", "A" * 32, "a" * 31, "a" * 32 + "/x"]:
        with pytest.raises(CheckError) as error:
            client_for(handler).revoke_key(bad)
        assert error.value.code == ExitCode.INVALID_INPUT
    assert seen == []


def test_503_retry_after_is_rate_limited_but_uncertain():
    def handler(request):
        return httpx.Response(503, json={}, headers={"Retry-After": "7"})

    with pytest.raises(UncertainError) as error:
        client_for(handler).me()
    assert error.value.code == ExitCode.RATE_LIMITED
    assert "retry after 7 seconds" in error.value.message


@pytest.mark.parametrize("value", ["soon", "Wed, 21 Oct 2026 07:28:00 GMT", "-5", "9" * 12])
def test_503_with_unusable_retry_after_is_api_failure(value):
    def handler(request):
        return httpx.Response(503, json={}, headers={"Retry-After": value})

    with pytest.raises(UncertainError) as error:
        client_for(handler).me()
    assert error.value.code == ExitCode.API_FAILURE
