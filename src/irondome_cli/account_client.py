"""The account API client: device login, identity, usage and API-key management.

Interface: the AccountApi Protocol. HttpAccountClient is the real adapter (httpx);
tests use fakes or an httpx.MockTransport. The bearer token is only ever sent to the
one configured app host: redirects are not followed and every path is relative.
Error messages are fixed strings: no response body, token or address is ever echoed.
"""

import re
import time
from typing import Any, Protocol
from urllib.parse import urlsplit

import httpx

from irondome_cli.email_check import CheckError
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret

CLIENT_ID = "irondome-cli"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
MAX_RESPONSE_BYTES = 64 * 1024
TOTAL_TIMEOUT = 30.0  # seconds for a whole request, on top of the per-read timeout
LOGIN_HINT = "Run: irondome-cli login"
KEY_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
_DEVICE_ERRORS = {
    "authorization_pending",
    "slow_down",
    "expired_token",
    "access_denied",
    "invalid_grant",
    "invalid_request",
}


class UncertainError(CheckError):
    """The request may have reached the server (timeout, network error, 5xx, bad body).
    For a mutation this means the outcome is unknown."""


class DeviceFlowError(Exception):
    """The token endpoint answered with a device-flow error code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class AccountApi(Protocol):
    def request_device_code(self) -> dict[str, Any]: ...
    def poll_device_token(self, device_code: str) -> dict[str, Any]:
        """Return the token grant, or raise DeviceFlowError (pending, slow_down, ...)."""
        ...
    def me(self) -> dict[str, Any]: ...
    def usage(self, period: str | None = None) -> dict[str, Any]: ...
    def list_keys(self) -> dict[str, Any]: ...
    def create_key(self, name: str, expires_in_days: int | None = None) -> dict[str, Any]: ...
    def revoke_key(self, key_id: str) -> dict[str, Any]: ...
    def sign_out(self) -> None: ...


def is_safe_web_url(value: str) -> bool:
    """https, or http://localhost, with a host and no embedded credentials."""
    try:
        parts = urlsplit(value)
        host = parts.hostname
        parts.port  # noqa: B018 - raises ValueError on a malformed port
    except ValueError:
        return False
    secure = parts.scheme == "https" or (parts.scheme == "http" and host == "localhost")
    return bool(secure and host and not parts.username and not parts.password)


def same_origin(value: str, base: str) -> bool:
    """True if both URLs have the same scheme, host and port (default ports resolved)."""
    try:
        a, b = urlsplit(value), urlsplit(base)
        default = {"https": 443, "http": 80}
        return (a.scheme, a.hostname, a.port or default.get(a.scheme)) == (
            b.scheme,
            b.hostname,
            b.port or default.get(b.scheme),
        )
    except ValueError:
        return False


def validate_app_url(raw: str) -> str:
    """Return the normalized base URL: https, or http://localhost for development."""
    value = raw.strip()
    if not is_safe_web_url(value) or urlsplit(value).query or urlsplit(value).fragment:
        raise CheckError(
            ExitCode.INVALID_INPUT,
            "The app URL must use https (http://localhost is allowed for development).",
        )
    return value.rstrip("/")


def validate_key_id(raw: str) -> str:
    if not KEY_ID_PATTERN.match(raw):
        raise CheckError(ExitCode.INVALID_INPUT, "A key id is 32 lowercase hex characters.")
    return raw


def _parse_retry_after(value: str | None) -> int | None:
    """Delay-seconds form only; an HTTP-date, junk or an absurd value is ignored."""
    if value is None:
        return None
    value = value.strip()
    if not value.isascii() or not value.isdigit() or len(value) > 7:
        return None
    return int(value)


def _error_for(status: int, code: str, retry_after: int | None = None) -> CheckError:
    auth = ExitCode.AUTH_FAILURE
    invalid = ExitCode.INVALID_INPUT
    api = ExitCode.API_FAILURE
    if status == 401:
        return CheckError(auth, f"Not logged in, or the login expired. {LOGIN_HINT}")
    if status == 403:
        if code == "reauthentication_required":
            return CheckError(auth, f"A recent login is required for this action. {LOGIN_HINT}")
        if code == "email_not_verified":
            return CheckError(auth, "Verify your email address in the IronDome dashboard first.")
        return CheckError(auth, f"This login is not allowed to do that. {LOGIN_HINT}")
    if status == 404:
        return CheckError(invalid, "Not found.")
    if status == 409:
        if code == "key_limit_reached":
            return CheckError(invalid, "API key limit reached. Revoke a key first.")
        return CheckError(api, "The account changed while the request ran. Try again.")
    if status == 429:
        return CheckError(ExitCode.RATE_LIMITED, "Rate limited. Wait a moment and try again.")
    if code == "invalid_period" or status == 400:
        return CheckError(invalid, "The request was rejected as invalid.")
    if status == 422:
        return CheckError(invalid, "That usage history is not available on this plan.")
    if 400 <= status < 500:
        return CheckError(invalid, "The request was rejected.")
    if status == 503 and code == "key_management_not_configured":
        # A definite answer: the server did nothing, so the outcome is not ambiguous.
        return CheckError(api, "API key management is not configured for this account.")
    if status == 503 and retry_after is not None:
        # Same mapping as `check`. Still an UncertainError: a 503 carrying no definite
        # error code may come from a proxy, so a create/revoke outcome stays unknown.
        return UncertainError(
            ExitCode.RATE_LIMITED,
            f"The service is temporarily unavailable. Please retry after {retry_after} seconds.",
        )
    return UncertainError(api, "The IronDome service failed to complete the request.")


class HttpAccountClient:
    def __init__(
        self,
        app_url: str,
        token: Secret | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 15.0,
    ) -> None:
        self._token = token
        self._client = httpx.Client(
            base_url=validate_app_url(app_url),
            transport=transport,
            timeout=httpx.Timeout(timeout, connect=min(timeout, 5.0)),
            follow_redirects=False,
        )

    def _send(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, Any], int | None]:
        headers = {"Accept": "application/json"}
        if self._token is not None:
            headers["Authorization"] = f"Bearer {self._token.reveal()}"
        started = time.monotonic()
        try:
            with self._client.stream(
                method, path, json=json, params=params, headers=headers
            ) as response:
                body = b""
                for chunk in response.iter_bytes():
                    body += chunk
                    if len(body) > MAX_RESPONSE_BYTES:
                        raise UncertainError(ExitCode.API_FAILURE, "The response was too large.")
                    if time.monotonic() - started > TOTAL_TIMEOUT:  # a slow drip never ends
                        raise UncertainError(ExitCode.API_FAILURE, "The request timed out.")
                status = response.status_code
                retry_after = _parse_retry_after(response.headers.get("retry-after"))
        except httpx.TimeoutException:
            raise UncertainError(ExitCode.API_FAILURE, "The request timed out.") from None
        except (httpx.HTTPError, httpx.InvalidURL):
            raise UncertainError(
                ExitCode.API_FAILURE, "Could not reach the IronDome service."
            ) from None
        try:
            data = httpx.Response(status, content=body).json()
        except ValueError:
            data = None
        return status, data if isinstance(data, dict) else {}, retry_after

    def _call(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        status, data, retry_after = self._send(method, path, **kwargs)
        if 200 <= status < 300:
            return data
        if 300 <= status < 400:
            raise CheckError(ExitCode.API_FAILURE, "Unexpected redirect from the service.")
        error = data.get("error")
        code = error.get("code") if isinstance(error, dict) else None
        raise _error_for(status, code if isinstance(code, str) else "", retry_after)

    def request_device_code(self) -> dict[str, Any]:
        return self._call("POST", "/api/auth/device/code", json={"client_id": CLIENT_ID})

    def poll_device_token(self, device_code: str) -> dict[str, Any]:
        body = {"grant_type": DEVICE_GRANT, "device_code": device_code, "client_id": CLIENT_ID}
        status, data, retry_after = self._send("POST", "/api/auth/device/token", json=body)
        if 200 <= status < 300:
            return data
        error = data.get("error")
        code = error.get("code") if isinstance(error, dict) else None
        if status == 400 and code in _DEVICE_ERRORS:
            raise DeviceFlowError(code)
        raise _error_for(status, code if isinstance(code, str) else "", retry_after)

    def me(self) -> dict[str, Any]:
        return self._call("GET", "/api/me")

    def usage(self, period: str | None = None) -> dict[str, Any]:
        return self._call("GET", "/api/usage", params={"period": period} if period else None)

    def list_keys(self) -> dict[str, Any]:
        return self._call("GET", "/api/keys")

    def create_key(self, name: str, expires_in_days: int | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"name": name}
        if expires_in_days is not None:
            body["expires_in_days"] = expires_in_days
        return self._call("POST", "/api/keys", json=body)

    def revoke_key(self, key_id: str) -> dict[str, Any]:
        # The id goes into a URL path: validate here too (the command also checks it
        # earlier, before any prompt).
        return self._call("DELETE", f"/api/keys/{validate_key_id(key_id)}")

    def sign_out(self) -> None:
        self._call("POST", "/api/auth/sign-out", json={})
