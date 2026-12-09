"""The device login flow. Interface: run_login(client, ...) -> TokenGrant.

Prints the user code and URL through `say` (stderr in the CLI), opens the browser
unless told not to, then polls. Sleep and clock are injected so tests run instantly.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from irondome_cli.account_client import (
    AccountApi,
    DeviceFlowError,
    is_safe_web_url,
    same_origin,
)
from irondome_cli.email_check import CheckError
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret

SLOW_DOWN_STEP = 5.0
MAX_INTERVAL = 60.0  # seconds between polls, whatever the server asks for
MAX_EXPIRY = 900.0  # seconds to wait for approval
MAX_TOKEN_LIFETIME = 90 * 86400.0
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


def _number(value: Any, default: float, *, low: float = 1.0, high: float = 86400.0) -> float:
    """A server-supplied number, clamped. Non-numbers and non-finite values use the default."""
    if isinstance(value, int | float) and not isinstance(value, bool):
        try:
            number = float(value)  # a huge JSON integer raises OverflowError here
        except OverflowError:
            number = math.inf if value > 0 else -math.inf
        if math.isfinite(number):
            return min(high, max(low, number))
        if not math.isnan(number):  # +/-infinity: the longest or shortest allowed
            return high if number > 0 else low
    return min(high, max(low, default))


def run_login(
    client: AccountApi,
    *,
    app_url: str,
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
    interval = _number(code.get("interval"), 5.0, high=MAX_INTERVAL)
    deadline = clock() + _number(code.get("expires_in"), 600.0, high=MAX_EXPIRY)

    # Never show or open an address on another host: the user is about to sign in there.
    if not (is_safe_web_url(uri) and same_origin(uri, app_url)):
        uri = f"{app_url.rstrip('/')}/device"
    say(f"Open {uri} and enter the code: {user_code}")
    if (
        open_browser
        and isinstance(complete, str)
        and is_safe_web_url(complete)
        and same_origin(complete, app_url)
    ):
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
            Secret(_text(grant, "access_token")),
            _number(grant.get("expires_in"), 3600.0, high=MAX_TOKEN_LIFETIME),
        )
