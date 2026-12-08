"""What a command produces. Commands return an Outcome; Output renders it."""

from dataclasses import dataclass
from enum import IntEnum
from typing import Any


class ExitCode(IntEnum):
    OK = 0
    UNEXPECTED = 1
    INVALID_INPUT = 2
    MISSING_CREDENTIALS = 3
    AUTH_FAILURE = 4
    API_FAILURE = 5
    RATE_LIMITED = 6


@dataclass(frozen=True)
class Success:
    data: dict[str, Any]
    human: str
    code: ExitCode = ExitCode.OK  # non-zero for a report that succeeded but found problems


@dataclass(frozen=True)
class Failure:
    code: ExitCode
    message: str


Outcome = Success | Failure
