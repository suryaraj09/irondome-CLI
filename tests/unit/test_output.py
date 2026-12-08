import io
import json

from irondome_cli.outcome import ExitCode, Failure, Success
from irondome_cli.output import present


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
