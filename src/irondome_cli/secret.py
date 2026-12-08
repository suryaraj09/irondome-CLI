"""Secret values and redaction. Nothing prints a secret except through reveal()."""

import re
from collections.abc import Iterable

MASK = "****"

# IronDome key formats, e.g. dome_acct_v1.<payload>.<signature>
_KEY_PATTERN = re.compile(r"dome_[a-z]+_v\d+\.[\x21-\x7e]+")


class Secret:
    """Wraps a credential so it cannot leak through repr, str or f-strings."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return f"Secret({MASK})"

    def __str__(self) -> str:
        return MASK


def redact(text: str, secrets: Iterable[Secret] = ()) -> str:
    """Mask registered secrets and anything shaped like an IronDome API key."""
    for secret in secrets:
        value = secret.reveal()
        if value:
            text = text.replace(value, MASK)
    return _KEY_PATTERN.sub(MASK, text)
