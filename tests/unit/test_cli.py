import re
from importlib.metadata import version

from typer.testing import CliRunner

from irondome_cli.cli import app

runner = CliRunner()

_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def plain(text: str) -> str:
    """Strip terminal colour codes, which CI environments may force on."""
    return _ANSI.sub("", text)


def test_version_flag_prints_installed_version():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert version("irondome-cli") in result.stdout


def test_help_lists_global_options():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for flag in ("--json", "--no-color", "--verbose", "--version"):
        assert flag in plain(result.stdout)


def test_no_args_shows_help():
    result = runner.invoke(app, [])
    assert "Usage" in plain(result.stdout)


COLOUR_SGR = re.compile(r"\x1b\[(?:[0-9;]*;)?(?:3[0-8]|4[0-8]|9[0-7]|10[0-7])(?:;[0-9;]*)?m")


def test_no_color_removes_colour_from_error_output(monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.setenv("NO_COLOR", "")  # registered, so the test restores it
    coloured = runner.invoke(app, ["check"])  # missing argument: a usage error
    assert coloured.exit_code == 2 and COLOUR_SGR.search(coloured.output)
    monkeypatch.setenv("NO_COLOR", "")  # registered, so the test restores it
    plain_run = runner.invoke(app, ["--no-color", "check"])
    assert plain_run.exit_code == 2 and not COLOUR_SGR.search(plain_run.output)
