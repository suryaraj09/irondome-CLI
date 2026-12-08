"""Render an Outcome: human or JSON, redacted, with the right stream and exit code."""

import json
from collections.abc import Iterable
from typing import TextIO

from irondome_cli.outcome import ExitCode, Failure, Outcome, Success
from irondome_cli.secret import Secret, mask_emails, redact


def present(
    outcome: Outcome,
    *,
    as_json: bool,
    stdout: TextIO,
    stderr: TextIO,
    secrets: Iterable[Secret] = (),
) -> int:
    """Write the outcome and return the process exit code.

    Successful data goes to stdout, errors to stderr. Every string passes through
    redact(), including the given secrets whatever their format, in every mode and
    at every verbosity. Error text also has email addresses masked.
    """
    if isinstance(outcome, Success):
        text = json.dumps(outcome.data, indent=2, sort_keys=True) if as_json else outcome.human
        print(redact(text, secrets), file=stdout)
        return int(ExitCode.OK)

    assert isinstance(outcome, Failure)
    if as_json:
        body = {"error": {"code": outcome.code.name, "message": outcome.message}}
        print(redact(mask_emails(json.dumps(body, indent=2, sort_keys=True)), secrets), file=stderr)
    else:
        print(redact(mask_emails(f"error: {outcome.message}"), secrets), file=stderr)
    return int(outcome.code)
