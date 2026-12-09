import io
import json

from irondome_cli.outcome import ExitCode, Failure, Success
from irondome_cli.output import present
from irondome_cli.secret import Secret


def run(outcome, as_json=False):
    out, err = io.StringIO(), io.StringIO()
    code = present(outcome, as_json=as_json, stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


def test_success_human_goes_to_stdout_with_exit_zero():
    code, out, err = run(Success(data={"valid": True}, human="valid: yes"))
    assert (code, out.strip(), err) == (0, "valid: yes", "")


def test_success_json_is_stable_and_sorted():
    code, out, err = run(Success(data={"b": 1, "a": 2}, human="x"), as_json=True)
    assert code == 0 and err == ""
    assert list(json.loads(out)) == ["a", "b"]


def test_failure_goes_to_stderr_with_mapped_exit_code():
    code, out, err = run(Failure(ExitCode.MISSING_CREDENTIALS, "no key"))
    assert code == int(ExitCode.MISSING_CREDENTIALS)
    assert out == "" and "no key" in err


def test_failure_json_has_code_and_message_on_stderr():
    code, out, err = run(Failure(ExitCode.INVALID_INPUT, "bad email"), as_json=True)
    body = json.loads(err)
    assert body == {"error": {"code": "INVALID_INPUT", "message": "bad email"}}
    assert out == "" and code == int(ExitCode.INVALID_INPUT)


def test_every_output_path_redacts_keys():
    leak = "dome_acct_v1.abcDEF123.sigSIG456"
    for outcome in (
        Success(data={"k": leak}, human=f"key {leak}"),
        Failure(ExitCode.API_FAILURE, f"rejected {leak}"),
    ):
        for as_json in (False, True):
            _, out, err = run(outcome, as_json=as_json)
            assert "abcDEF123" not in out + err


def test_exit_codes_are_distinct_and_stable():
    values = {c.name: int(c) for c in ExitCode}
    assert values == {
        "OK": 0,
        "UNEXPECTED": 1,
        "INVALID_INPUT": 2,
        "MISSING_CREDENTIALS": 3,
        "AUTH_FAILURE": 4,
        "API_FAILURE": 5,
        "RATE_LIMITED": 6,
    }


def test_failure_text_masks_email_addresses_in_both_modes():
    outcome = Failure(ExitCode.API_FAILURE, "lookup failed for alice@example.com")
    for as_json in (False, True):
        _, out, err = run(outcome, as_json=as_json)
        assert "alice@example.com" not in out + err


def test_success_output_keeps_the_email_the_user_asked_about():
    _, out, _ = run(Success(data={"email": "alice@example.com"}, human="alice@example.com: ok"))
    assert "alice@example.com" in out


def test_registered_secrets_are_masked_even_when_not_key_shaped():
    key = Secret("plain-key-without-prefix")
    for outcome in (
        Failure(ExitCode.API_FAILURE, "rejected plain-key-without-prefix"),
        Success(data={"echo": "plain-key-without-prefix"}, human="plain-key-without-prefix"),
    ):
        for as_json in (False, True):
            out, err = io.StringIO(), io.StringIO()
            present(outcome, as_json=as_json, stdout=out, stderr=err, secrets=[key])
            assert "plain-key-without-prefix" not in out.getvalue() + err.getvalue()


def test_success_can_carry_a_non_zero_exit_code_and_still_print_to_stdout():
    code, out, err = run(Success(data={"ok": False}, human="report", code=ExitCode.API_FAILURE))
    assert code == int(ExitCode.API_FAILURE) and out.strip() == "report" and err == ""


def test_json_redaction_keeps_the_document_valid_and_removes_the_key():
    leak = "dome_acct_v1.abcDEF123.sigSIG456"
    data = {"note": f"key {leak}", "list": [leak, "x"], "k": f"{leak}, tail"}
    for outcome, stream in (
        (Success(data=data, human="x"), 1),
        (Failure(ExitCode.API_FAILURE, f"bad {leak}"), 2),
    ):
        _, out, err = run(outcome, as_json=True)
        text = out if stream == 1 else err
        assert json.loads(text)
        assert "abcDEF123" not in text and "sigSIG456" not in text


def test_verbose_adds_a_redacted_exit_line_on_stderr():
    from irondome_cli.outcome import ExitCode, Failure, Success

    out, err = io.StringIO(), io.StringIO()
    code = present(
        Failure(ExitCode.API_FAILURE, "boom"), as_json=False, stdout=out, stderr=err, verbose=True
    )
    assert code == 5
    assert err.getvalue().splitlines()[-1] == "irondome-cli: exit API_FAILURE (5)"
    quiet = io.StringIO()
    present(Success({}, "ok"), as_json=False, stdout=out, stderr=quiet)
    assert quiet.getvalue() == ""  # nothing extra without --verbose


def test_verbose_never_disables_redaction():
    from irondome_cli.outcome import ExitCode, Failure
    from irondome_cli.secret import Secret

    secret = "plain-secret-value"
    out, err = io.StringIO(), io.StringIO()
    present(
        Failure(ExitCode.AUTH_FAILURE, f"rejected {secret} for a@example.com"),
        as_json=False, stdout=out, stderr=err, secrets=[Secret(secret)], verbose=True,
    )
    assert secret not in err.getvalue() and "a@example.com" not in err.getvalue()


def test_present_strips_escape_sequences_from_server_text():
    out, err = io.StringIO(), io.StringIO()
    failure = Failure(ExitCode.API_FAILURE, "bad \x1b[2Jnotice\r")
    present(failure, as_json=False, stdout=out, stderr=err)
    present(Success({}, "ok \x1b]0;x\x07"), as_json=False, stdout=out, stderr=err)
    assert "\x1b" not in err.getvalue() + out.getvalue()
    assert "\r" not in err.getvalue() + out.getvalue()
