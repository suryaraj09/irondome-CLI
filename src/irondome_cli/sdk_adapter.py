"""Real EmailChecker backed by the official IronDome SDK."""

import irondome

from irondome_cli.email_check import CheckError, CheckResult
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret

# Codes seen from the SDK docs and from the live API ("invalid_authorization" is what the service
# returns for a malformed or unknown key). The HTTP status is the reliable signal, so a 401 or 403
# is an authentication failure whatever its code.
_AUTH_CODES = frozenset(
    {
        "invalid_api_key",
        "expired_api_key",
        "revoked_api_key",
        "insufficient_scope",
        "invalid_authorization",
    }
)
_AUTH_STATUSES = frozenset({401, 403})


def _api_error(error: irondome.APIError) -> CheckError:
    if error.code in _AUTH_CODES or error.status_code in _AUTH_STATUSES:
        return CheckError(
            ExitCode.AUTH_FAILURE,
            "The API key was rejected. Check that it is current and has not been revoked.",
        )
    unavailable = error.status_code == 503 and error.retry_after_seconds is not None
    if error.code == "monthly_quota_exceeded" or error.status_code == 429 or unavailable:
        message = (
            "The service is temporarily unavailable."
            if unavailable
            else "Rate limit or quota exceeded."
        )
        if error.retry_after_seconds is not None:
            message += f" Please retry after {error.retry_after_seconds} seconds."
        return CheckError(ExitCode.RATE_LIMITED, message)
    if error.code == "invalid_email" or error.status_code in (400, 422):
        return CheckError(ExitCode.INVALID_INPUT, "The service rejected the email address.")
    message = f"The service returned an error (HTTP {error.status_code})."
    if error.request_id:
        message += f" Request id: {error.request_id}."
    return CheckError(ExitCode.API_FAILURE, message)


def _map_error(error: irondome.IronDomeError) -> CheckError:
    if isinstance(error, irondome.APIError):
        return _api_error(error)
    if isinstance(error, irondome.ValidationError):
        return CheckError(ExitCode.INVALID_INPUT, "The email address was rejected as invalid.")
    if isinstance(error, irondome.TimeoutError):
        return CheckError(ExitCode.API_FAILURE, "The request timed out.")
    if isinstance(error, irondome.TransportError):
        return CheckError(ExitCode.API_FAILURE, "Could not reach the IronDome service.")
    if isinstance(error, irondome.BusyError):
        return CheckError(ExitCode.API_FAILURE, "The client is busy; try again.")
    if isinstance(error, irondome.ProtocolError):
        return CheckError(ExitCode.API_FAILURE, "The service sent an unexpected response.")
    return CheckError(ExitCode.API_FAILURE, "The IronDome client failed.")


class SdkChecker:
    """EmailChecker using irondome.Client. A client is built per check and always closed."""

    def __init__(self, key: Secret, *, timeout: float | None = None) -> None:
        self._key = key
        self._timeout = timeout
        self._new_client().close()  # fail fast on a malformed key

    def _new_client(self) -> irondome.Client:
        try:
            return irondome.Client(self._key.reveal())
        except irondome.ConfigurationError:
            raise CheckError(
                ExitCode.AUTH_FAILURE, "The API key is not in a valid format."
            ) from None

    def check(self, email: str, *, timeout: float | None = None) -> CheckResult:
        effective = timeout if timeout is not None else self._timeout
        client = self._new_client()
        try:
            result = client.check(email, timeout=effective)
        except CheckError:
            raise
        except irondome.IronDomeError as error:
            raise _map_error(error) from None
        finally:
            client.close()
        return CheckResult(
            provider=result.provider,
            valid=result.valid,
            disposable=result.disposable,
            reason=result.reason,
            request_id=result.request_id,
            detector_version=result.detector_version,
        )

    def __repr__(self) -> str:
        return "SdkChecker(key=Secret(****))"
