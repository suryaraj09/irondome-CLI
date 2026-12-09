"""Real EmailChecker and health probe: a small direct client for the IronDome API.

Two calls only: POST /v1/check (Bearer key, one email) and GET /healthz (no credentials).
Safety properties: https only, redirects never followed (so the key is only ever sent to the
configured origin), no cookies, proxies and other environment settings ignored, response size
capped, and the response validated strictly. A billable check is never retried. Error text is
fixed: no response body, key or email address is ever echoed.
"""

import json
import math
import re
import ssl
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from http.cookiejar import CookieJar, DefaultCookiePolicy
from typing import Any

import httpx

from irondome_cli.email_check import CheckError, CheckResult
from irondome_cli.health import ProbeError
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret

BASE_URL = "https://api.irondome.dev"
MAX_RESPONSE_BYTES = 16_384
MAX_EMAIL_BODY_BYTES = 1024
TOTAL_TIMEOUT_FACTOR = 2.0  # whole-request deadline, as a multiple of the per-read timeout
_KEY_FORMAT = re.compile(r"[\x21-\x7e]{1,4096}")
_METADATA = re.compile(r"[A-Za-z0-9._:-]{1,128}")
_PROVIDERS = frozenset({"gmail", "microsoft", "icloud", "proton", "yahoo", "custom"})
_REASONS = frozenset({"blocked_email", "blocked_domain", "allowed_domain", "not_listed"})
_BLOCKED = frozenset({"blocked_email", "blocked_domain"})
# "invalid_authorization" is what the service returns for a malformed or unknown key. The HTTP
# status is the reliable signal, so a 401 or 403 is an authentication failure whatever its code.
_AUTH_CODES = frozenset(
    {
        "authorization_required",
        "invalid_authorization",
        "invalid_api_key",
        "expired_api_key",
        "inactive_api_key",
        "revoked_api_key",
        "insufficient_scope",
    }
)
_AUTH_STATUSES = frozenset({401, 403})


class _Cookieless(DefaultCookiePolicy):
    def set_ok(self, cookie: Any, request: Any) -> bool:
        return False

    def return_ok(self, cookie: Any, request: Any) -> bool:
        return False


def _metadata(value: str | None) -> str | None:
    return value if value and _METADATA.fullmatch(value) else None


def _retry_after(value: str | None) -> int | None:
    if not value or len(value) > 128:
        return None
    try:
        if value.isascii() and value.isdigit():
            return min(86400, int(value))
        when = parsedate_to_datetime(value)
        if when.tzinfo is None:
            return None
        return min(86400, max(0, math.ceil((when - datetime.now(UTC)).total_seconds())))
    except (ValueError, TypeError, OverflowError):
        return None


def _api_error(
    status: int, code: str, request_id: str | None, retry_after: int | None
) -> CheckError:
    if code in _AUTH_CODES or status in _AUTH_STATUSES:
        return CheckError(
            ExitCode.AUTH_FAILURE,
            "The API key was rejected. Check that it is current and has not been revoked.",
        )
    unavailable = status == 503 and retry_after is not None
    if code == "monthly_quota_exceeded" or status == 429 or unavailable:
        message = (
            "The service is temporarily unavailable."
            if unavailable
            else "Rate limit or quota exceeded."
        )
        if retry_after is not None:
            message += f" Please retry after {retry_after} seconds."
        return CheckError(ExitCode.RATE_LIMITED, message)
    if code == "invalid_email" or status in (400, 422):
        return CheckError(ExitCode.INVALID_INPUT, "The service rejected the email address.")
    message = f"The service returned an error (HTTP {status})."
    if request_id:
        message += f" Request id: {request_id}."
    return CheckError(ExitCode.API_FAILURE, message)


def _result(data: dict[str, Any], request_id: str | None, version: str | None) -> CheckResult:
    provider, reason, disposable = data.get("provider"), data.get("reason"), data.get("disposable")
    if (
        not isinstance(provider, str)
        or provider not in _PROVIDERS
        or not isinstance(reason, str)
        or reason not in _REASONS
        or data.get("valid") is not True
        or type(disposable) is not bool
        or disposable != (reason in _BLOCKED)
    ):
        raise CheckError(ExitCode.API_FAILURE, "The service sent an unexpected response.")
    return CheckResult(
        provider=provider,
        valid=True,
        disposable=disposable,
        reason=reason,
        request_id=request_id,
        detector_version=version,
    )


def _open_client(timeout: float, transport: httpx.BaseTransport | None) -> httpx.Client:
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return httpx.Client(
        base_url=BASE_URL,
        transport=transport,
        verify=context if transport is None else True,
        timeout=httpx.Timeout(timeout, connect=min(timeout, 2.0)),
        follow_redirects=False,
        trust_env=False,
        cookies=CookieJar(policy=_Cookieless()),
    )


def _send(
    client: httpx.Client, method: str, path: str, timeout: float, **kwargs: Any
) -> tuple[int, httpx.Headers, bytes]:
    """One request, body read under a size cap and a total deadline. Raises CheckError."""
    started = time.monotonic()
    try:
        with client.stream(method, path, **kwargs) as response:
            body = b""
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_RESPONSE_BYTES:
                    raise CheckError(ExitCode.API_FAILURE, "The response was too large.")
                if time.monotonic() - started > timeout * TOTAL_TIMEOUT_FACTOR:
                    raise CheckError(ExitCode.API_FAILURE, "The request timed out.")
            return response.status_code, response.headers, body
    except httpx.TimeoutException:
        raise CheckError(ExitCode.API_FAILURE, "The request timed out.") from None
    except (httpx.HTTPError, httpx.InvalidURL):
        raise CheckError(ExitCode.API_FAILURE, "Could not reach the IronDome service.") from None


def _json(headers: httpx.Headers, body: bytes) -> Any:
    if headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        return None
    try:
        return json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeError, RecursionError):
        return None


class HttpChecker:
    """EmailChecker over the IronDome HTTP API. A client is built per check and closed."""

    def __init__(
        self,
        key: Secret,
        *,
        timeout: float | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not _KEY_FORMAT.fullmatch(key.reveal()):
            raise CheckError(ExitCode.AUTH_FAILURE, "The API key is not in a valid format.")
        self._key = key
        self._timeout = timeout
        self._transport = transport

    def check(self, email: str, *, timeout: float | None = None) -> CheckResult:
        effective = timeout if timeout is not None else self._timeout
        effective = 5.0 if effective is None else effective
        if not math.isfinite(effective) or effective <= 0:
            raise CheckError(ExitCode.INVALID_INPUT, "The timeout must be greater than 0.")
        try:
            body = json.dumps({"email": email}, ensure_ascii=False, separators=(",", ":")).encode()
        except (UnicodeError, TypeError):
            raise CheckError(
                ExitCode.INVALID_INPUT, "The email address was rejected as invalid."
            ) from None
        if len(body) > MAX_EMAIL_BODY_BYTES:
            raise CheckError(ExitCode.INVALID_INPUT, "The email address was rejected as invalid.")
        headers = {
            "accept": "application/json",
            "accept-encoding": "identity",
            "cache-control": "no-store",
            "content-type": "application/json",
            "authorization": f"Bearer {self._key.reveal()}",
        }
        client = _open_client(effective, self._transport)
        try:
            status, response_headers, raw = _send(
                client, "POST", "/v1/check", effective, content=body, headers=headers
            )
        finally:
            client.close()
        request_id = _metadata(response_headers.get("x-request-id"))
        data = _json(response_headers, raw)
        if status != 200:
            error = data.get("error") if isinstance(data, dict) else None
            code = error.get("code") if isinstance(error, dict) else None
            raise _api_error(
                status,
                code if isinstance(code, str) else "",
                request_id,
                _retry_after(response_headers.get("retry-after")),
            )
        if not isinstance(data, dict):
            raise CheckError(ExitCode.API_FAILURE, "The service sent an unexpected response.")
        return _result(data, request_id, _metadata(response_headers.get("x-detector-base-version")))

    def __repr__(self) -> str:
        return "HttpChecker(key=Secret(****))"


def probe_health(timeout: float, *, transport: httpx.BaseTransport | None = None) -> None:
    """GET the unauthenticated health endpoint (no credentials are sent). Raises ProbeError."""
    client = _open_client(timeout, transport)
    try:
        try:
            status, headers, raw = _send(
                client, "GET", "/healthz", timeout,
                headers={"accept": "application/json", "accept-encoding": "identity"},
            )
        except CheckError as error:
            if "timed out" in error.message:
                raise ProbeError("The health check timed out.") from None
            raise ProbeError("Could not reach the IronDome service.") from None
    finally:
        client.close()
    data = _json(headers, raw)
    if status != 200 or not isinstance(data, dict) or data.get("status") != "ok":
        raise ProbeError("The IronDome service returned an unexpected response.")
