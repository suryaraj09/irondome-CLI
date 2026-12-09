"""The email-check module.

Interface: run_check(email, checker) -> Outcome. Validation, error mapping and result
shaping live here. The API client sits behind the EmailChecker seam, with a real adapter
(check_client.HttpChecker) and fakes in tests.
"""

import re
from dataclasses import dataclass
from typing import Protocol

from irondome_cli.outcome import ExitCode, Failure, Outcome, Success

_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
MAX_EMAIL_LENGTH = 254


@dataclass(frozen=True)
class CheckResult:
    """Result of one email check. The result of one check, as the API returns it."""

    provider: str
    valid: bool
    disposable: bool
    reason: str
    request_id: str | None = None
    detector_version: str | None = None


class CheckError(Exception):
    """A failure with a CLI exit code. The message must be safe to print: it must
    never contain an API key, a raw response body, or the email being checked."""

    def __init__(self, code: ExitCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class EmailChecker(Protocol):
    def check(self, email: str, *, timeout: float | None = None) -> CheckResult:
        """Check one address. Raise CheckError for any expected failure."""
        ...


def validate_email(raw: str) -> str:
    """Return the trimmed address or raise CheckError(INVALID_INPUT).

    Only a shape check: the server decides what is deliverable or disposable.
    """
    email = raw.strip()
    if not email or len(email) > MAX_EMAIL_LENGTH or not _EMAIL.match(email):
        raise CheckError(ExitCode.INVALID_INPUT, "Not a valid email address.")
    return email


def run_check(email: str, checker: EmailChecker, *, timeout: float | None = None) -> Outcome:
    """Validate, check, and shape the result. Never raises; never echoes the address
    in an error. A disposable address is a successful check (exit 0): read the data."""
    try:
        address = validate_email(email)
        result = checker.check(address, timeout=timeout)
    except CheckError as error:
        return Failure(error.code, error.message)
    except Exception:  # noqa: BLE001 - raw messages could carry sensitive data
        return Failure(ExitCode.UNEXPECTED, "Unexpected error while checking the address.")

    verdict = "disposable" if result.disposable else "not disposable"
    human = f"{address}: {verdict} (provider: {result.provider}, reason: {result.reason})"
    data = {
        "detector_version": result.detector_version,
        "disposable": result.disposable,
        "email": address,
        "provider": result.provider,
        "reason": result.reason,
        "request_id": result.request_id,
        "valid": result.valid,
    }
    return Success(data=data, human=human)
