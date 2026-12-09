"""irondome-cli doctor: aggregate each module's health into one shareable report.

Reports never contain credential values, email addresses, usernames or file paths.
"""

import platform
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, Protocol

from irondome_cli import __version__, config
from irondome_cli.health import Check, ProbeError, Status
from irondome_cli.outcome import ExitCode, Success

MIN_PYTHON = (3, 11)
_SYMBOL = {Status.OK: "[ok]  ", Status.WARN: "[warn]", Status.FAIL: "[FAIL]", Status.SKIP: "[skip]"}

Probe = Callable[[float], None]


class _Version(Protocol):
    major: int
    minor: int
    micro: int


def check_cli_version() -> Check:
    return Check("cli", Status.OK, f"irondome-cli {__version__}")


def check_runtime(version: _Version) -> Check:
    detail = (
        f"Python {version.major}.{version.minor}.{version.micro} "
        f"({platform.python_implementation()}) on {platform.system()}"
    )
    if (version.major, version.minor) < MIN_PYTHON:
        return Check(
            "python", Status.FAIL, detail,
            f"Install Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer.",
        )
    return Check("python", Status.OK, detail)


def check_config(
    env: Mapping[str, str] | None = None, path: Path | None = None
) -> Check:
    """Report whether config.json exists and is usable. Never includes its path or contents."""
    file = path or config.config_file(env)
    if not file.exists():
        return Check("config", Status.OK, "No config.json; using the defaults.")
    if config.read(env, file) is None:
        return Check(
            "config", Status.WARN, "config.json is not a readable JSON object, so it is ignored.",
            'Fix or delete it. The only setting is {"animation": false}.',
        )
    return Check("config", Status.OK, "config.json found.")


def check_reachable(probe: Probe, *, offline: bool, timeout: float) -> Check:
    """Run the injected probe against the IronDome health endpoint (no API key is sent)."""
    if offline:
        return Check("api", Status.SKIP, "Skipped (--offline).")
    try:
        probe(timeout)
    except ProbeError as error:
        return Check(
            "api", Status.FAIL, str(error),
            "Check your network, proxy or firewall, then retry.",
            ExitCode.API_FAILURE,
        )
    except Exception:  # noqa: BLE001 - raw messages could carry sensitive data
        return Check(
            "api", Status.FAIL, "The reachability probe failed unexpectedly.",
            "Retry with --offline to skip this check.", ExitCode.API_FAILURE,
        )
    return Check("api", Status.OK, "The IronDome service is reachable.")


def run_doctor(checks: list[Check]) -> Success:
    """Aggregate checks. The report always goes to stdout; the exit code reflects failures
    (highest specific code wins)."""
    failed = [c for c in checks if c.status is Status.FAIL]
    code = ExitCode.OK
    if failed:
        # Independent of check order: the highest specific code wins; a failure with no
        # code of its own (python, sdk) exits UNEXPECTED.
        code = max(c.exit_code or ExitCode.UNEXPECTED for c in failed)
    lines: list[str] = []
    for c in checks:
        lines.append(f"{_SYMBOL[c.status]} {c.name}: {c.detail}")
        if c.hint and c.status is not Status.OK:
            lines.append(f"         hint: {c.hint}")
    summary = "All checks passed." if not failed else f"{len(failed)} check(s) failed."
    lines.append(summary)
    data: dict[str, Any] = {
        "checks": [
            {"detail": c.detail, "hint": c.hint, "name": c.name, "status": c.status.value}
            for c in checks
        ],
        "ok": not failed,
    }
    return Success(data=data, human="\n".join(lines), code=code)
