import json
import re

import pytest
from typer.testing import CliRunner

from irondome_cli.cli import app
from irondome_cli.credentials import ENV_VAR
from irondome_cli.email_check import CheckError, CheckResult
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret

runner = CliRunner()
KEY = "dome_acct_v1.payload123.signature456"
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


class FakeChecker:
    def __init__(self, error: CheckError | None = None) -> None:
        self.error = error
        self.calls: list[tuple[str, float | None]] = []

    def check(self, email: str, *, timeout: float | None = None) -> CheckResult:
        self.calls.append((email, timeout))
        if self.error:
            raise self.error
        return CheckResult(
            provider="example",
            valid=True,
            disposable=False,
            reason="ok",
            request_id="req_1",
            detector_version="v1",
        )


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeChecker:
    checker = FakeChecker()
    monkeypatch.setattr("irondome_cli.cli.make_checker", lambda key, timeout: checker)
    monkeypatch.delenv(ENV_VAR, raising=False)
    return checker


def test_success_human_output(fake: FakeChecker):
    result = runner.invoke(app, ["check", "a@b.com"], env={ENV_VAR: KEY})
    assert result.exit_code == 0
    assert "a@b.com: not disposable" in result.stdout
    assert fake.calls == [("a@b.com", 5.0)]


def test_json_output_has_stable_keys(fake: FakeChecker):
    result = runner.invoke(app, ["--json", "check", "a@b.com"], env={ENV_VAR: KEY})
    assert result.exit_code == 0
    assert set(json.loads(result.stdout)) == {
        "detector_version",
        "disposable",
        "email",
        "provider",
        "reason",
        "request_id",
        "valid",
    }


def test_timeout_is_passed_through(fake: FakeChecker):
    result = runner.invoke(app, ["check", "a@b.com", "--timeout", "2.5"], env={ENV_VAR: KEY})
    assert result.exit_code == 0
    assert fake.calls == [("a@b.com", 2.5)]


@pytest.mark.parametrize("value", ["0", "-1"])
def test_non_positive_timeout_is_invalid_input(fake: FakeChecker, value: str):
    result = runner.invoke(app, ["check", "a@b.com", "--timeout", value], env={ENV_VAR: KEY})
    assert result.exit_code == ExitCode.INVALID_INPUT
    assert "Traceback" not in result.stderr
    assert fake.calls == []


def test_missing_key_exits_3_and_names_env_var(fake: FakeChecker):
    result = runner.invoke(app, ["check", "a@b.com"])
    assert result.exit_code == ExitCode.MISSING_CREDENTIALS
    assert ENV_VAR in result.stderr
    assert fake.calls == []


def test_key_stdin_reaches_checker_factory(monkeypatch: pytest.MonkeyPatch, fake: FakeChecker):
    seen: list[Secret] = []

    def make(key: Secret, timeout: float | None) -> FakeChecker:
        seen.append(key)
        return fake

    monkeypatch.setattr("irondome_cli.cli.make_checker", make)
    result = runner.invoke(app, ["check", "a@b.com", "--key-stdin"], input=KEY + "\n")
    assert result.exit_code == 0
    assert len(seen) == 1
    assert KEY not in result.stdout + result.stderr


def test_key_stdin_empty_is_missing_credentials(fake: FakeChecker):
    result = runner.invoke(app, ["check", "a@b.com", "--key-stdin"], input="")
    assert result.exit_code == ExitCode.MISSING_CREDENTIALS


def test_invalid_email_exits_2_without_calling_checker(fake: FakeChecker):
    result = runner.invoke(app, ["check", "not-an-email"], env={ENV_VAR: KEY})
    assert result.exit_code == ExitCode.INVALID_INPUT
    assert fake.calls == []


def test_invalid_email_reported_without_key(fake: FakeChecker):
    result = runner.invoke(app, ["check", "not-an-email"])
    assert result.exit_code == ExitCode.INVALID_INPUT


@pytest.mark.parametrize(
    "code", [ExitCode.AUTH_FAILURE, ExitCode.API_FAILURE, ExitCode.RATE_LIMITED]
)
def test_check_error_exit_code_propagates(fake: FakeChecker, code: ExitCode):
    fake.error = CheckError(code, "boom")
    result = runner.invoke(app, ["check", "a@b.com"], env={ENV_VAR: KEY})
    assert result.exit_code == code
    assert "boom" in result.stderr


def test_key_in_error_message_is_masked(fake: FakeChecker):
    fake.error = CheckError(ExitCode.API_FAILURE, f"failed with {KEY}")
    result = runner.invoke(app, ["check", "a@b.com"], env={ENV_VAR: KEY})
    assert result.exit_code == ExitCode.API_FAILURE
    assert KEY not in result.stdout + result.stderr


def test_checker_construction_error_maps_to_failure(monkeypatch: pytest.MonkeyPatch):
    def make(key: Secret, timeout: float | None) -> FakeChecker:
        raise CheckError(ExitCode.AUTH_FAILURE, "malformed key")

    monkeypatch.setattr("irondome_cli.cli.make_checker", make)
    result = runner.invoke(app, ["check", "a@b.com"], env={ENV_VAR: KEY})
    assert result.exit_code == ExitCode.AUTH_FAILURE


def test_help_documents_options_and_has_no_key_option():
    result = runner.invoke(app, ["check", "--help"])
    text = _ANSI.sub("", result.stdout)
    assert "--key-stdin" in text
    assert "--timeout" in text
    assert "--api-key" not in text


def test_key_in_any_format_is_masked_if_an_error_mentions_it(monkeypatch: pytest.MonkeyPatch):
    odd_key = "not-a-dome-shaped-key"
    checker = FakeChecker(error=CheckError(ExitCode.API_FAILURE, f"server echoed {odd_key}"))
    monkeypatch.setattr("irondome_cli.cli.make_checker", lambda key, timeout: checker)
    result = runner.invoke(app, ["check", "a@b.com"], env={ENV_VAR: odd_key})
    assert result.exit_code == int(ExitCode.API_FAILURE)
    assert odd_key not in result.stdout + result.stderr


def test_checker_construction_failure_is_a_safe_unexpected_error(monkeypatch):
    def boom(key, timeout):
        raise ImportError("secret detail dome_acct_v1.a.b")

    monkeypatch.setattr("irondome_cli.cli.make_checker", boom)
    monkeypatch.delenv(ENV_VAR, raising=False)
    result = runner.invoke(app, ["check", "a@b.com"], env={ENV_VAR: KEY})
    assert result.exit_code == ExitCode.UNEXPECTED
    assert "Traceback" not in result.output and "secret detail" not in result.output
