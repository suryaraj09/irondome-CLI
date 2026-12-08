"""Resolve the email-check API key.

Account authentication is a separate credential kind and is intentionally not
implemented here: the backend has no CLI-capable flow yet (see docs/API_INTEGRATION.md).
"""

from collections.abc import Mapping
from typing import TextIO

from irondome_cli.secret import Secret

ENV_VAR = "IRONDOME_API_KEY"


class MissingCredentialsError(Exception):
    """No email-check API key was supplied."""


def resolve_email_check_key(
    *,
    env: Mapping[str, str],
    key_stdin: bool = False,
    stdin: TextIO | None = None,
) -> Secret:
    """Return the key from stdin (when requested) or the environment.

    The key is never accepted as a command-line argument, so it cannot end up in
    shell history or process listings.
    """
    if key_stdin:
        value = (stdin.readline() if stdin is not None else "").strip()
        source = "stdin"
    else:
        value = env.get(ENV_VAR, "").strip()
        source = ENV_VAR
    if not value:
        raise MissingCredentialsError(
            f"No API key found in {source}. Set {ENV_VAR} or pass --key-stdin."
        )
    return Secret(value)
