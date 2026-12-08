"""Render an Outcome: human or JSON, redacted, with the right stream and exit code."""

import json
from typing import TextIO

from irondome_cli.outcome import ExitCode, Failure, Outcome, Success
from irondome_cli.secret import redact


def present(outcome: Outcome, *, as_json: bool, stdout: TextIO, stderr: TextIO) -> int:
    """Write the outcome and return the process exit code.

    Successful data goes to stdout, errors to stderr. Every string passes through
    redact(), whatever the mode or verbosity.
    """
    if isinstance(outcome, Success):
        text = json.dumps(outcome.data, indent=2, sort_keys=True) if as_json else outcome.human
        print(redact(text), file=stdout)
        return int(ExitCode.OK)

    assert isinstance(outcome, Failure)
    if as_json:
        body = {"error": {"code": outcome.code.name, "message": outcome.message}}
        print(redact(json.dumps(body, indent=2, sort_keys=True)), file=stderr)
    else:
        print(redact(f"error: {outcome.message}"), file=stderr)
    return int(outcome.code)
