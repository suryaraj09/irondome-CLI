"""The device login flow. Interface: run_login(client, ...) -> TokenGrant.

Prints the user code and URL through `say` (stderr in the CLI), opens the browser
unless told not to, then polls. Sleep and clock are injected so tests run instantly.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from irondome_cli.account_client import AccountApi, DeviceFlowError, is_safe_web_url
from irondome_cli.email_check import CheckError
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret

SLOW_DOWN_STEP = 5.0
_FAILURES = {
    "expired_token": "The login code expired. Run the command again.",
    "access_denied": "Login was denied in the browser.",
    "invalid_grant": "The login code is no longer valid. Run the command again.",
    "invalid_request": "The login request was rejected. Run the command again.",
}


@dataclass(frozen=True)
class TokenGrant:
    access_token: Secret
    expires_in: float


def _text(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value:
        raise CheckError(ExitCode.API_FAILURE, "Unexpected response from the service.")
    return value


def _number(value: Any, default: float) -> float:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return default


def run_login(
    client: AccountApi,
    *,
    open_browser: bool,
    say: Callable[[str], None],
    sleep: Callable[[float], None],
    clock: Callable[[], float],
    opener: Callable[[str], object],
) -> TokenGrant:
    code = client.request_device_code()
    device_code = _text(code, "device_code")
    user_code = _text(code, "user_code")
    uri = _text(code, "verification_uri")
    complete = code.get("verification_uri_complete")
    interval = max(1.0, _number(code.get("interval"), 5.0))
    deadline = clock() + max(1.0, _number(code.get("expires_in"), 600.0))

    say(f"Open {uri} and enter the code: {user_code}")
    if open_browser and isinstance(complete, str) and is_safe_web_url(complete):
        try:
            opener(complete)
        except Exception:  # noqa: BLE001 - a missing browser is not fatal
            say("Could not open a browser; use the address above.")
    say("Waiting for approval in the browser...")

    while True:
        sleep(interval)
        if clock() >= deadline:
            raise CheckError(ExitCode.AUTH_FAILURE, "Timed out waiting for approval.")
        try:
            grant = client.poll_device_token(device_code)
        except DeviceFlowError as error:
            if error.code == "authorization_pending":
                continue
            if error.code == "slow_down":
                interval += SLOW_DOWN_STEP
                continue
            raise CheckError(
                ExitCode.AUTH_FAILURE, _FAILURES.get(error.code, _FAILURES["invalid_request"])
            ) from None
        return TokenGrant(
            Secret(_text(grant, "access_token")), max(1.0, _number(grant.get("expires_in"), 3600.0))
        )
