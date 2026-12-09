import getpass
import os
import sys
from collections import namedtuple

import pytest

from irondome_cli.credentials import ENV_VAR, check_credentials
from irondome_cli.doctor import (
    check_cli_version,
    check_config,
    check_reachable,
    check_runtime,
    run_doctor,
)
from irondome_cli.health import Check, ProbeError, Status
from irondome_cli.outcome import ExitCode, Success

KEY = "dome_acct_v1.payload123.signature456"
V = namedtuple("V", "major minor micro")


def ok(name="x"):
    return Check(name, Status.OK, "fine")


def test_all_ok_exits_zero_and_lists_every_check():
    outcome = run_doctor([ok("a"), ok("b")])
    assert isinstance(outcome, Success) and outcome.code is ExitCode.OK
    assert outcome.data["ok"] is True
    assert [c["name"] for c in outcome.data["checks"]] == ["a", "b"]
    assert "a" in outcome.human and "b" in outcome.human


def test_warn_and_skip_do_not_fail_the_run():
    checks = [Check("w", Status.WARN, "meh", "try this"), Check("s", Status.SKIP, "off")]
    outcome = run_doctor(checks)
    assert outcome.code is ExitCode.OK and outcome.data["ok"] is True


def test_exit_code_is_the_highest_specific_code_whatever_the_order():
    auth = Check("c", Status.FAIL, "no key", "set it", ExitCode.MISSING_CREDENTIALS)
    api = Check("n", Status.FAIL, "down", "retry", ExitCode.API_FAILURE)
    plain = Check("p", Status.FAIL, "old python", "upgrade")
    for checks in ([ok(), auth, api], [api, auth], [plain, api], [api, plain]):
        outcome = run_doctor(checks)
        assert outcome.code is ExitCode.API_FAILURE and outcome.data["ok"] is False


def test_warnings_do_not_fail_the_report():
    outcome = run_doctor([ok(), Check("w", Status.WARN, "meh", "maybe")])
    assert outcome.code is ExitCode.OK and outcome.data["ok"] is True


def test_failure_without_a_specific_code_uses_unexpected():
    outcome = run_doctor([Check("r", Status.FAIL, "old python", "upgrade")])
    assert outcome.code is ExitCode.UNEXPECTED


def test_every_non_ok_check_shows_its_hint_and_ok_checks_show_none():
    outcome = run_doctor([ok("fine"), Check("bad", Status.FAIL, "broken", "do the thing")])
    assert "do the thing" in outcome.human
    assert outcome.data["checks"][0]["hint"] is None
    assert outcome.data["checks"][1]["hint"] == "do the thing"


def test_runtime_check_passes_on_supported_python_and_fails_below_3_11():
    assert check_runtime(V(3, 12, 1)).status is Status.OK
    old = check_runtime(V(3, 10, 9))
    assert old.status is Status.FAIL and old.hint


def test_cli_version_check_reports_the_version():
    check = check_cli_version()
    assert check.status is Status.OK and "irondome-cli" in check.detail


def test_credentials_present_never_shows_the_value():
    check = check_credentials({ENV_VAR: KEY})
    assert check.status is Status.OK
    assert KEY not in check.detail and "payload123" not in check.detail


@pytest.mark.parametrize("env", [{}, {ENV_VAR: "   "}])
def test_credentials_missing_warns_without_forcing_an_exit_code(env):
    check = check_credentials(env)
    assert check.status is Status.WARN and check.exit_code is None
    assert ENV_VAR in check.hint


def test_config_check_reports_environment_only_mode():
    assert check_config().status is Status.OK


def test_reachable_ok_when_probe_succeeds():
    assert check_reachable(lambda timeout: None, offline=False, timeout=3).status is Status.OK


def test_reachable_skipped_offline_without_calling_the_probe():
    def boom(timeout):
        raise AssertionError("must not be called")

    assert check_reachable(boom, offline=True, timeout=3).status is Status.SKIP


def test_reachable_fails_with_hint_and_api_exit_code_when_probe_fails():
    def down(timeout):
        raise ProbeError("Could not reach the IronDome service.")

    check = check_reachable(down, offline=False, timeout=3)
    assert check.status is Status.FAIL and check.exit_code is ExitCode.API_FAILURE and check.hint


def test_unexpected_probe_exception_text_is_not_shown():
    def weird(timeout):
        raise RuntimeError("secret internal detail")

    check = check_reachable(weird, offline=False, timeout=3)
    assert check.status is Status.FAIL and "secret internal detail" not in check.detail


def test_report_is_safe_to_share(monkeypatch):
    monkeypatch.setenv(ENV_VAR, KEY)
    checks = [
        check_cli_version(),
        check_runtime(sys.version_info),
        check_config(),
        check_credentials(os.environ),
        check_reachable(lambda t: None, offline=True, timeout=1),
    ]
    outcome = run_doctor(checks)
    blob = outcome.human + repr(outcome.data)
    for private in (KEY, "payload123", os.path.expanduser("~"), getpass.getuser(), "@"):
        assert private not in blob


def test_config_check_discovers_the_file_without_showing_it(tmp_path):
    path = tmp_path / "config.json"
    missing = check_config(path=path)
    assert missing.status is Status.OK and "defaults" in missing.detail
    path.write_text('{"animation": false}', encoding="utf-8")
    found = check_config(path=path)
    assert found.status is Status.OK and "found" in found.detail
    path.write_text("nope", encoding="utf-8")
    broken = check_config(path=path)
    assert broken.status is Status.WARN and broken.hint
    for check in (missing, found, broken):
        assert str(tmp_path) not in check.detail + (check.hint or "")
