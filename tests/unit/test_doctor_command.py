import json
import re

import pytest
from typer.testing import CliRunner

from irondome_cli.cli import app
from irondome_cli.credentials import ENV_VAR
from irondome_cli.health import ProbeError
from irondome_cli.outcome import ExitCode

runner = CliRunner()
KEY = "dome_acct_v1.payload123.signature456"
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


@pytest.fixture
def probe(monkeypatch: pytest.MonkeyPatch):
    state = {"calls": 0, "error": None}

    def fake(timeout: float) -> None:
        state["calls"] += 1
        if state["error"]:
            raise state["error"]

    monkeypatch.setattr("irondome_cli.cli.make_probe", lambda: fake)
    return state


def test_healthy_setup_exits_zero(probe):
    result = runner.invoke(app, ["doctor"], env={ENV_VAR: KEY})
    assert result.exit_code == 0
    assert "All checks passed." in result.stdout
    assert probe["calls"] == 1


def test_missing_key_exits_3_with_a_hint_on_stdout(probe):
    result = runner.invoke(app, ["doctor"], env={ENV_VAR: ""})
    assert result.exit_code == int(ExitCode.MISSING_CREDENTIALS)
    assert ENV_VAR in result.stdout and "hint" in result.stdout


def test_unreachable_service_exits_5_with_a_hint(probe):
    probe["error"] = ProbeError("Could not reach the IronDome service.")
    result = runner.invoke(app, ["doctor"], env={ENV_VAR: KEY})
    assert result.exit_code == int(ExitCode.API_FAILURE)
    assert "Could not reach" in result.stdout and "hint" in result.stdout


def test_offline_skips_the_probe(probe):
    result = runner.invoke(app, ["doctor", "--offline"], env={ENV_VAR: KEY})
    assert result.exit_code == 0 and probe["calls"] == 0 and "skip" in result.stdout


def test_json_report_has_stable_shape(probe):
    result = runner.invoke(app, ["--json", "doctor", "--offline"], env={ENV_VAR: KEY})
    data = json.loads(result.stdout)
    assert set(data) == {"checks", "ok"}
    assert {c["name"] for c in data["checks"]} == {
        "cli", "python", "config", "credentials", "sdk", "api",
    }
    assert all(set(c) == {"detail", "hint", "name", "status"} for c in data["checks"])


@pytest.mark.parametrize("args", [["doctor"], ["--json", "doctor"], ["--verbose", "doctor"]])
def test_the_key_never_appears_in_any_mode(probe, args):
    result = runner.invoke(app, args, env={ENV_VAR: KEY})
    assert "payload123" not in result.stdout + result.stderr


def test_non_positive_timeout_is_invalid_input(probe):
    result = runner.invoke(app, ["doctor", "--timeout", "0"], env={ENV_VAR: KEY})
    assert result.exit_code == int(ExitCode.INVALID_INPUT)


def test_help_lists_the_doctor_command():
    result = runner.invoke(app, ["--help"])
    assert "doctor" in _ANSI.sub("", result.stdout)
