"""SDK-related diagnostics. The SDK is imported lazily so a missing SDK is a finding,
not a crash."""

from importlib.metadata import PackageNotFoundError, version

from irondome_cli.health import Check, ProbeError, Status

# The health endpoint is unauthenticated: the SDK sends no Authorization header for it, so
# this placeholder is never transmitted and the user's real key is not needed.
_PLACEHOLDER_KEY = "doctor-placeholder-key"


def check_sdk() -> Check:
    try:
        return Check("sdk", Status.OK, f"irondome-sdk {version('irondome-sdk')}")
    except PackageNotFoundError:
        return Check(
            "sdk", Status.FAIL, "The IronDome Python SDK is not installed.",
            "Reinstall irondome-cli so its dependencies are installed.",
        )


def probe_health(timeout: float) -> None:
    """Call the unauthenticated health endpoint. Raises ProbeError with fixed text."""
    try:
        import irondome
    except ImportError:
        raise ProbeError("The IronDome Python SDK is not installed.") from None
    client = irondome.Client(_PLACEHOLDER_KEY)
    try:
        client.warmup(timeout=timeout)
    except irondome.TimeoutError:
        raise ProbeError("The health check timed out.") from None
    except irondome.TransportError:
        raise ProbeError("Could not reach the IronDome service.") from None
    except irondome.IronDomeError:
        raise ProbeError("The IronDome service returned an unexpected response.") from None
    finally:
        client.close()
