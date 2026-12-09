"""Typer application: parses arguments and delegates. No domain logic lives here."""

import os
import sys
from typing import Annotated

import typer

from irondome_cli import __version__, account_commands, sunrise
from irondome_cli.credentials import (
    ENV_VAR,
    MissingCredentialsError,
    check_credentials,
    resolve_email_check_key,
)
from irondome_cli.doctor import (
    Probe,
    check_cli_version,
    check_config,
    check_reachable,
    check_runtime,
    run_doctor,
)
from irondome_cli.email_check import CheckError, CheckResult, EmailChecker, run_check
from irondome_cli.outcome import ExitCode, Failure, Outcome
from irondome_cli.output import present
from irondome_cli.secret import Secret

DEFAULT_CHECK_TIMEOUT = 5.0  # matches the SDK client default

app = typer.Typer(
    name="irondome-cli",
    help="Command-line interface for IronDome.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_show_locals=False,  # a crash must never print locals such as the token
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"irondome-cli {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    ctx: typer.Context,
    json_output: bool = typer.Option(False, "--json", help="Machine-readable JSON output."),
    no_color: bool = typer.Option(False, "--no-color", help="Disable colored output."),
    verbose: bool = typer.Option(False, "--verbose", help="More detail. Never disables redaction."),
    no_anim: bool = typer.Option(
        False, "--no-anim", help="Skip the startup animation (also: IRONDOME_NO_ANIM=1)."
    ),
    version: bool = typer.Option(
        False, "--version", callback=_version_callback, is_eager=True, help="Show version and exit."
    ),
) -> None:
    ctx.obj = {"json": json_output, "no_color": no_color, "verbose": verbose}
    if no_color:
        os.environ["NO_COLOR"] = "1"  # honoured by the help and error rendering that follows
    sunrise.maybe_play(no_anim, json_output=json_output, no_color=no_color)


def make_checker(key: Secret, timeout: float | None) -> EmailChecker:
    """Build the real checker. The SDK is imported lazily so --help does not need it."""
    from irondome_cli.sdk_adapter import SdkChecker

    return SdkChecker(key, timeout=timeout)


def make_probe() -> Probe:
    """The real reachability probe. Lazy import keeps --help independent of the SDK."""
    from irondome_cli.sdk_health import probe_health

    return probe_health


class _LazyChecker:
    """Resolves the key and builds the real checker on first use, so run_check owns
    validation (it runs first) and its catch-all also covers checker construction."""

    def __init__(self, key_stdin: bool, timeout: float | None, secrets: list[Secret]) -> None:
        self._key_stdin = key_stdin
        self._timeout = timeout
        self._secrets = secrets

    def check(self, email: str, *, timeout: float | None = None) -> CheckResult:
        try:
            key = resolve_email_check_key(
                env=os.environ, key_stdin=self._key_stdin, stdin=sys.stdin
            )
        except MissingCredentialsError as error:
            raise CheckError(ExitCode.MISSING_CREDENTIALS, str(error)) from None
        self._secrets.append(key)  # so output redaction knows the key, whatever its format
        return make_checker(key, self._timeout).check(email, timeout=timeout)


def _check(
    email: str, key_stdin: bool, timeout: float | None, secrets: list[Secret]
) -> Outcome:
    if timeout is not None and timeout <= 0:
        return Failure(ExitCode.INVALID_INPUT, "--timeout must be greater than 0.")
    return run_check(email, _LazyChecker(key_stdin, timeout, secrets), timeout=timeout)


@app.command()
def check(
    ctx: typer.Context,
    email: Annotated[str, typer.Argument(help="Email address to check.")],
    key_stdin: Annotated[
        bool, typer.Option("--key-stdin", help="Read the API key from the first line of stdin.")
    ] = False,
    timeout: Annotated[
        float | None,
        typer.Option("--timeout", help="Request timeout in seconds (> 0). Default: 5."),
    ] = DEFAULT_CHECK_TIMEOUT,
) -> None:
    """Check whether an email address is disposable. The key comes from IRONDOME_API_KEY."""
    secrets: list[Secret] = []
    outcome = _check(email, key_stdin, timeout, secrets)
    code = present(
        outcome,
        as_json=ctx.obj["json"],
        stdout=sys.stdout,
        stderr=sys.stderr,
        secrets=secrets,
        verbose=ctx.obj["verbose"],
    )
    raise typer.Exit(code)


@app.command()
def doctor(
    ctx: typer.Context,
    offline: Annotated[
        bool, typer.Option("--offline", help="Skip the network reachability check.")
    ] = False,
    timeout: Annotated[
        float, typer.Option("--timeout", help="Reachability timeout in seconds (> 0).")
    ] = 5.0,
) -> None:
    """Diagnose your setup. The report never contains credentials or personal data."""
    from irondome_cli.sdk_health import check_sdk

    if timeout <= 0:
        outcome: Outcome = Failure(ExitCode.INVALID_INPUT, "--timeout must be greater than 0.")
    else:
        outcome = run_doctor(
            [
                check_cli_version(),
                check_runtime(sys.version_info),
                check_config(),
                check_credentials(os.environ),
                check_sdk(),
                check_reachable(make_probe(), offline=offline, timeout=timeout),
            ]
        )
    key = os.environ.get(ENV_VAR, "").strip()
    secrets = [Secret(key)] if key else []
    code = present(
        outcome,
        as_json=ctx.obj["json"],
        stdout=sys.stdout,
        stderr=sys.stderr,
        secrets=secrets,
        verbose=ctx.obj["verbose"],
    )
    raise typer.Exit(code)


account_commands.register(app)
