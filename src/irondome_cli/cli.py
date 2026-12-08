"""Typer application: parses arguments and delegates. No domain logic lives here."""

import typer

from irondome_cli import __version__

app = typer.Typer(
    name="irondome-cli",
    help="Command-line interface for IronDome.",
    no_args_is_help=True,
    add_completion=False,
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
    version: bool = typer.Option(
        False, "--version", callback=_version_callback, is_eager=True, help="Show version and exit."
    ),
) -> None:
    ctx.obj = {"json": json_output, "no_color": no_color, "verbose": verbose}
