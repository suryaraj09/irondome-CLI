"""Shared types for diagnostics. Each module reports its own health as a Check."""

from dataclasses import dataclass
from enum import StrEnum

from irondome_cli.outcome import ExitCode


class Status(StrEnum):
    OK = "ok"
    WARN = "warn"
    FAIL = "fail"
    SKIP = "skip"


@dataclass(frozen=True)
class Check:
    """One diagnostic result. detail and hint must be safe to share: no secrets,
    no email addresses, no usernames or paths."""

    name: str
    status: Status
    detail: str
    hint: str | None = None
    exit_code: ExitCode | None = None


class ProbeError(Exception):
    """A reachability probe failed. The message must be fixed text, safe to print."""
