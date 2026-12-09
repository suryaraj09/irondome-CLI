"""Secret values and redaction. Nothing prints a secret except through reveal()."""

import re
from collections.abc import Iterable

MASK = "****"

# IronDome key formats, e.g. dome_acct_v1.<payload>.<signature>
# The key body stops at quotes, backslashes, commas, closing brackets, whitespace and angle
# brackets so redacting already-serialised JSON never swallows its structure.
_KEY_PATTERN = re.compile(r"dome_[a-z]+_v\d+\.[^\s\"'\\,}\]<>]+")
# Control characters (ESC, CR, BEL, DEL, C1) in text from a server could rewrite the terminal;
# newline and tab are kept.
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_EMAIL_PATTERN = re.compile(r"[^\s@<>\"']+@[^\s@<>\"']+\.[^\s@<>\"']+")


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


def mask_emails(text: str) -> str:
    """Mask anything shaped like an email address. Used on error and log text."""
    return _EMAIL_PATTERN.sub(MASK, text)


def clean(text: str) -> str:
    """Remove terminal control characters from text that came from outside the process."""
    return _CONTROL.sub("", text)
