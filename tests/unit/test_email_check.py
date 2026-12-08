import pytest

from irondome_cli.email_check import CheckError, CheckResult, run_check, validate_email
from irondome_cli.outcome import ExitCode, Failure, Success


class FakeChecker:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []

    def check(self, email, *, timeout=None):
        self.calls.append((email, timeout))
        if self.error:
            raise self.error
        return self.result


OK = CheckResult(provider="gmail", valid=True, disposable=False, reason="not_listed",
                 request_id="req-1", detector_version="v9")


def test_success_shapes_stable_json_data_and_human_line():
    outcome = run_check("  Alice@Example.com ", FakeChecker(OK))
    assert isinstance(outcome, Success)
    assert outcome.data == {
        "detector_version": "v9", "disposable": False, "email": "Alice@Example.com",
        "provider": "gmail", "reason": "not_listed", "request_id": "req-1", "valid": True,
    }
    assert "not disposable" in outcome.human and "gmail" in outcome.human


def test_disposable_address_is_still_a_successful_check():
    bad = CheckResult("custom", True, True, "blocked_domain")
    outcome = run_check("a@mailinator.com", FakeChecker(bad))
    assert isinstance(outcome, Success) and outcome.data["disposable"] is True
    assert "disposable" in outcome.human and "not disposable" not in outcome.human


def test_timeout_is_passed_to_the_checker():
    checker = FakeChecker(OK)
    run_check("a@b.co", checker, timeout=2.5)
    assert checker.calls == [("a@b.co", 2.5)]


@pytest.mark.parametrize("raw", ["", "   ", "nope", "a@b", "a b@c.com", "@c.com", "a@@c.com",
                                 "x" * 250 + "@c.com"])
def test_invalid_input_fails_without_calling_the_checker(raw):
    checker = FakeChecker(OK)
    outcome = run_check(raw, checker)
    assert outcome == Failure(ExitCode.INVALID_INPUT, "Not a valid email address.")
    assert checker.calls == []


def test_validation_error_message_never_echoes_the_input():
    with pytest.raises(CheckError) as exc:
        validate_email("secret.person@bad")
    assert "secret.person" not in str(exc.value)


@pytest.mark.parametrize(
    "code", [ExitCode.AUTH_FAILURE, ExitCode.API_FAILURE, ExitCode.RATE_LIMITED]
)
def test_check_errors_keep_their_exit_code_and_message(code):
    outcome = run_check("a@b.co", FakeChecker(error=CheckError(code, "boom")))
    assert outcome == Failure(code, "boom")


def test_unexpected_exceptions_become_a_generic_failure_without_their_text():
    outcome = run_check("a@b.co", FakeChecker(error=RuntimeError("leaks dome_acct_v1.x.y")))
    assert outcome.code is ExitCode.UNEXPECTED
    assert "dome_acct" not in outcome.message and "leaks" not in outcome.message
