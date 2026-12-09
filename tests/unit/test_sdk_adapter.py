"""SdkChecker maps the SDK onto EmailChecker without touching the network."""

from typing import Any

import irondome
import pytest

from irondome_cli import sdk_adapter
from irondome_cli.email_check import CheckError, CheckResult
from irondome_cli.outcome import ExitCode
from irondome_cli.sdk_adapter import SdkChecker
from irondome_cli.secret import Secret

KEY = "dome_acct_v1.payload.signature"
EMAIL = "someone@example.com"


class FakeClient:
    instances: list["FakeClient"] = []
    outcome: Any = None

    def __init__(self, api_key: str, **options: Any) -> None:
        self.api_key = api_key
        self.options = options
        self.closed = 0
        self.check_timeout: object = "unset"
        FakeClient.instances.append(self)

    def check(self, email: str, *, timeout: float | None = None) -> Any:
        self.check_timeout = timeout
        if isinstance(FakeClient.outcome, BaseException):
            raise FakeClient.outcome
        return FakeClient.outcome

    def close(self) -> None:
        self.closed += 1


@pytest.fixture(autouse=True)
def fake_client(monkeypatch: pytest.MonkeyPatch) -> type[FakeClient]:
    FakeClient.instances = []
    FakeClient.outcome = irondome.CheckResult("gmail", True, False, "not_listed", "req-1", "v9")
    monkeypatch.setattr(sdk_adapter.irondome, "Client", FakeClient)
    return FakeClient


def run(outcome: BaseException) -> CheckError:
    FakeClient.outcome = outcome
    with pytest.raises(CheckError) as info:
        SdkChecker(Secret(KEY)).check(EMAIL)
    return info.value


def test_success_conversion_and_close() -> None:
    result = SdkChecker(Secret(KEY)).check(EMAIL, timeout=2.5)
    assert result == CheckResult("gmail", True, False, "not_listed", "req-1", "v9")
    assert isinstance(result, CheckResult)
    used = FakeClient.instances[-1]
    assert used.api_key == KEY
    assert used.check_timeout == 2.5
    assert used.closed == 1
    assert all(client.closed >= 1 for client in FakeClient.instances)


def test_constructor_timeout_is_default() -> None:
    SdkChecker(Secret(KEY), timeout=7.0).check(EMAIL)
    assert FakeClient.instances[-1].check_timeout == 7.0


def test_malformed_key_is_auth_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(api_key: str, **options: Any) -> None:
        raise irondome.ConfigurationError(f"bad {api_key}")

    monkeypatch.setattr(sdk_adapter.irondome, "Client", boom)
    with pytest.raises(CheckError) as info:
        SdkChecker(Secret(KEY))
    assert info.value.code == ExitCode.AUTH_FAILURE
    assert info.value.message == "The API key is not in a valid format."
    assert KEY not in repr(info.value) and KEY not in str(info.value)


def api(status: int, code: str, rid: str | None = None, retry: int | None = None) -> Exception:
    return irondome.APIError(status, code, rid, retry)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (api(401, "invalid_api_key"), ExitCode.AUTH_FAILURE),
        (api(401, "expired_api_key"), ExitCode.AUTH_FAILURE),
        (api(401, "revoked_api_key"), ExitCode.AUTH_FAILURE),
        (api(403, "insufficient_scope"), ExitCode.AUTH_FAILURE),
        (api(401, "invalid_authorization"), ExitCode.AUTH_FAILURE),  # seen on the live API
        (api(401, "some_future_code"), ExitCode.AUTH_FAILURE),  # status alone is enough
        (api(403, "some_future_code"), ExitCode.AUTH_FAILURE),
        (api(429, "monthly_quota_exceeded"), ExitCode.RATE_LIMITED),
        (api(429, "http_error"), ExitCode.RATE_LIMITED),
        (api(200, "monthly_quota_exceeded"), ExitCode.RATE_LIMITED),
        (api(422, "invalid_email"), ExitCode.INVALID_INPUT),
        (api(400, "invalid_json"), ExitCode.INVALID_INPUT),
        (api(422, "http_error"), ExitCode.INVALID_INPUT),
        (api(500, "internal_error"), ExitCode.API_FAILURE),
        (api(503, "service_unavailable"), ExitCode.API_FAILURE),
        (api(503, "service_unavailable", None, 12), ExitCode.RATE_LIMITED),
        (irondome.TimeoutError("x"), ExitCode.API_FAILURE),
        (irondome.TransportError("x"), ExitCode.API_FAILURE),
        (irondome.BusyError("x"), ExitCode.API_FAILURE),
        (irondome.ProtocolError("x"), ExitCode.API_FAILURE),
        (irondome.ClosedError("x"), ExitCode.API_FAILURE),
        (irondome.ValidationError("x"), ExitCode.INVALID_INPUT),
    ],
)
def test_exit_code_mapping(error: Exception, expected: ExitCode) -> None:
    assert run(error).code == expected


def test_timeout_and_transport_messages_differ() -> None:
    timed_out = run(irondome.TimeoutError("x")).message
    unreachable = run(irondome.TransportError("x")).message
    assert timed_out != unreachable
    assert "timed out" in timed_out


def test_retry_after_only_when_present() -> None:
    assert "retry after 30 seconds" in run(api(429, "monthly_quota_exceeded", None, 30)).message
    assert "retry" not in run(api(429, "monthly_quota_exceeded", None, None)).message.lower()


def test_503_with_retry_after_carries_the_hint() -> None:
    message = run(api(503, "service_unavailable", None, 12)).message
    assert "retry after 12 seconds" in message


def test_503_without_retry_after_is_api_failure() -> None:
    error = run(api(503, "service_unavailable", None, None))
    assert error.code == ExitCode.API_FAILURE
    assert "retry after" not in error.message.lower()


def test_generic_api_failure_includes_status_and_request_id() -> None:
    message = run(api(502, "http_error", "req-abc")).message
    assert "502" in message and "req-abc" in message
    assert "req-" not in run(api(502, "http_error", None)).message


def test_check_error_passes_through() -> None:
    original = CheckError(ExitCode.INVALID_INPUT, "mine")
    assert run(original) is original


def test_unknown_exceptions_are_not_caught() -> None:
    FakeClient.outcome = RuntimeError("boom")
    with pytest.raises(RuntimeError):
        SdkChecker(Secret(KEY)).check(EMAIL)
    assert FakeClient.instances[-1].closed == 1


@pytest.mark.parametrize(
    "error",
    [
        irondome.ValidationError(f"{EMAIL} {KEY}"),
        irondome.TransportError(f"{EMAIL} {KEY}"),
        irondome.APIError(500, "internal_error", "req-1", None),
        irondome.APIError(401, "invalid_api_key", None, None),
        irondome.APIError(429, "monthly_quota_exceeded", None, 5),
    ],
)
def test_client_closed_and_nothing_leaks(error: Exception) -> None:
    caught = run(error)
    assert FakeClient.instances[-1].closed == 1
    for text in (caught.message, str(caught), repr(caught)):
        assert KEY not in text and EMAIL not in text
    checker = SdkChecker(Secret(KEY))
    assert KEY not in repr(checker) and KEY not in str(vars(checker))
