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
