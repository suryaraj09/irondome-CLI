"""Render an Outcome: human or JSON, redacted, with the right stream and exit code."""

import json
from collections.abc import Iterable
from typing import TextIO

from irondome_cli.outcome import Outcome, Success
from irondome_cli.secret import Secret, clean, mask_emails, redact


def present(
    outcome: Outcome,
    *,
    as_json: bool,
    stdout: TextIO,
    stderr: TextIO,
    secrets: Iterable[Secret] = (),
    verbose: bool = False,
) -> int:
    """Write the outcome and return the process exit code.

    Successful data goes to stdout, errors to stderr. Every string passes through
    redact(), including the given secrets whatever their format, in every mode and
    at every verbosity. Error text also has email addresses masked. With ``verbose`` a final
    line naming the exit code goes to stderr, redacted like everything else.
    """
    code = _write(outcome, as_json=as_json, stdout=stdout, stderr=stderr, secrets=secrets)
    if verbose:
        print(redact(f"irondome-cli: exit {outcome.code.name} ({code})", secrets), file=stderr)
    return code


def _write(
    outcome: Outcome, *, as_json: bool, stdout: TextIO, stderr: TextIO, secrets: Iterable[Secret]
) -> int:
    if isinstance(outcome, Success):
        text = json.dumps(outcome.data, indent=2, sort_keys=True) if as_json else outcome.human
        print(clean(redact(text, secrets)), file=stdout)
        return int(outcome.code)

    if as_json:
        body = {"error": {"code": outcome.code.name, "message": outcome.message}}
        text = redact(mask_emails(json.dumps(body, indent=2, sort_keys=True)), secrets)
    else:
        text = redact(mask_emails(f"error: {outcome.message}"), secrets)
    print(clean(text), file=stderr)
    return int(outcome.code)
