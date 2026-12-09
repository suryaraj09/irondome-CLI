"""Where the account token lives, and how a command finds it.

Interface: TokenStore (load/save/delete one TokenRecord) and resolve_session().
The default store is the OS keyring. FileStore is an explicit opt-in (--store file):
the token sits in a 0600 file under the user config directory, so any process running
as the same user can read it. Prefer the keyring; use the file only where none exists.
IRONDOME_ACCOUNT_TOKEN (+ IRONDOME_APP_URL) is a read-only source for CI and wins over
anything stored. Tokens are wrapped in Secret and never printed.
"""

import contextlib
import json
import os
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from irondome_cli.account_client import LOGIN_HINT, validate_app_url
from irondome_cli.config import default_config_dir
from irondome_cli.email_check import CheckError
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret

TOKEN_ENV = "IRONDOME_ACCOUNT_TOKEN"
APP_URL_ENV = "IRONDOME_APP_URL"
SERVICE = "irondome-cli"
_KEYRING_USER = "account-token"
_NO_STORE = (
    "No usable system keyring. Re-run login with --store file, or set "
    f"{TOKEN_ENV} and {APP_URL_ENV}."
)


@dataclass(frozen=True)
class TokenRecord:
    app_url: str
    access_token: Secret
    expires_at: float  # unix seconds


class TokenSource(Protocol):
    def load(self) -> TokenRecord | None: ...


class TokenStore(TokenSource, Protocol):
    def save(self, record: TokenRecord) -> None: ...
    def delete(self) -> None: ...


def _dump(record: TokenRecord) -> str:
    return json.dumps(
        {
            "app_url": record.app_url,
            "access_token": record.access_token.reveal(),
            "expires_at": record.expires_at,
        }
    )


def _parse(text: str | None) -> TokenRecord | None:
    try:
        data: Any = json.loads(text or "")
        return TokenRecord(
            str(data["app_url"]), Secret(str(data["access_token"])), float(data["expires_at"])
        )
    except (ValueError, KeyError, TypeError):
        return None  # missing or corrupt: behave as logged out


class KeyringStore:
    def __init__(self, backend: Any = None) -> None:
        self._backend = backend

    def _keyring(self) -> Any:
        if self._backend is not None:
            return self._backend
        import keyring

        return keyring

    def _guard(self, action: Any) -> Any:
        from keyring.errors import KeyringError, PasswordDeleteError

        try:
            return action()
        except PasswordDeleteError:
            raise  # "nothing stored": delete() treats it as success
        except KeyringError:
            raise CheckError(ExitCode.INVALID_INPUT, _NO_STORE) from None

    def load(self) -> TokenRecord | None:
        return _parse(self._guard(lambda: self._keyring().get_password(SERVICE, _KEYRING_USER)))

    def save(self, record: TokenRecord) -> None:
        self._guard(lambda: self._keyring().set_password(SERVICE, _KEYRING_USER, _dump(record)))

    def delete(self) -> None:
        from keyring.errors import PasswordDeleteError

        try:
            self._guard(lambda: self._keyring().delete_password(SERVICE, _KEYRING_USER))
        except PasswordDeleteError:
            pass  # nothing stored


class FileStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path if path is not None else default_config_dir() / "account-token.json"

    def load(self) -> TokenRecord | None:
        try:
            return _parse(self.path.read_text(encoding="utf-8"))
        except OSError:
            return None

    def save(self, record: TokenRecord) -> None:
        try:
            created = not self.path.parent.exists()
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if created:  # never change the mode of a folder the user already had
                with contextlib.suppress(OSError):  # not supported on every platform
                    os.chmod(self.path.parent, 0o700)
            # A fresh, randomly named file (created exclusively, mode 0600) in the same folder:
            # nothing pre-planted at a fixed name can be followed or reused.
            fd, name = tempfile.mkstemp(dir=self.path.parent, prefix=".token-", suffix=".tmp")
            try:
                handle = os.fdopen(fd, "w", encoding="utf-8")
            except BaseException:
                os.close(fd)
                with contextlib.suppress(OSError):
                    os.unlink(name)
                raise
            try:
                with handle:
                    handle.write(_dump(record))
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(name, self.path)
            except BaseException:
                with contextlib.suppress(OSError):
                    os.unlink(name)
                raise
        except OSError:
            raise CheckError(ExitCode.API_FAILURE, "Could not write the token file.") from None

    def delete(self) -> None:
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            raise CheckError(ExitCode.API_FAILURE, "Could not delete the token file.") from None


class AnyStore:
    """Read and delete across the keyring and the file; used by commands after login.
    It is a TokenSource with delete(), not a TokenStore: login picks one store to save to."""

    def __init__(self, stores: list[TokenStore]) -> None:
        self._stores = stores

    def load(self) -> TokenRecord | None:
        for store in self._stores:
            try:
                record = store.load()
            except CheckError:
                continue  # an unusable keyring must not hide a file token
            if record is not None:
                return record
        return None

    def delete(self) -> None:
        errors: list[CheckError] = []
        for store in self._stores:
            try:
                store.delete()
            except CheckError as error:
                errors.append(error)
        if len(errors) == len(self._stores):
            raise errors[0]


@dataclass(frozen=True)
class Session:
    app_url: str
    token: Secret
    from_env: bool


def resolve_session(env: Mapping[str, str], store: TokenSource, now: float) -> Session:
    """Env token first (read-only), then the store. Raise CheckError when logged out."""
    env_token = env.get(TOKEN_ENV, "").strip()
    if env_token:
        app_url = env.get(APP_URL_ENV, "").strip()
        if not app_url:
            raise CheckError(ExitCode.INVALID_INPUT, f"{TOKEN_ENV} needs {APP_URL_ENV} as well.")
        return Session(validate_app_url(app_url), Secret(env_token), from_env=True)
    record = store.load()
    if record is None:
        raise CheckError(ExitCode.AUTH_FAILURE, f"Not logged in. {LOGIN_HINT}")
    if record.expires_at <= now:
        raise CheckError(ExitCode.AUTH_FAILURE, f"Your login has expired. {LOGIN_HINT}")
    return Session(validate_app_url(record.app_url), record.access_token, from_env=False)
