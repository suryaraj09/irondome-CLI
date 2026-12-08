import os
import stat
import sys

import pytest
from keyring.backends import fail
from keyring.errors import PasswordDeleteError

from irondome_cli.email_check import CheckError
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret
from irondome_cli.token_store import (
    AnyStore,
    FileStore,
    KeyringStore,
    TokenRecord,
    resolve_session,
)

RECORD = TokenRecord("https://app.example.com", Secret("tok_abc"), 2_000.0)


class MemoryKeyring:
    def __init__(self):
        self.data: dict[tuple[str, str], str] = {}

    def get_password(self, service, user):
        return self.data.get((service, user))

    def set_password(self, service, user, value):
        self.data[(service, user)] = value

    def delete_password(self, service, user):
        if (service, user) not in self.data:
            raise PasswordDeleteError("none")
        del self.data[(service, user)]


def test_keyring_round_trip_and_delete():
    backend = MemoryKeyring()
    store = KeyringStore(backend)
    assert store.load() is None
    store.save(RECORD)
    assert ("irondome-cli", "account-token") in backend.data
    loaded = store.load()
    assert loaded and loaded.access_token.reveal() == "tok_abc" and loaded.expires_at == 2000.0
    store.delete()
    store.delete()  # deleting nothing is fine
    assert store.load() is None


def test_keyring_without_backend_explains_alternatives():
    with pytest.raises(CheckError) as error:
        KeyringStore(fail.Keyring()).save(RECORD)
    assert error.value.code == ExitCode.INVALID_INPUT
    assert "--store file" in error.value.message
    assert "IRONDOME_ACCOUNT_TOKEN" in error.value.message


def test_file_store_round_trip_and_delete(tmp_path):
    store = FileStore(tmp_path / "cfg" / "token.json")
    assert store.load() is None
    store.save(RECORD)
    assert store.load().access_token.reveal() == "tok_abc"
    store.delete()
    assert store.load() is None


def test_corrupt_file_acts_logged_out(tmp_path):
    path = tmp_path / "t.json"
    path.write_text("{not json")
    assert FileStore(path).load() is None


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")
def test_file_store_permissions(tmp_path):
    store = FileStore(tmp_path / "cfg" / "token.json")
    store.save(RECORD)
    store.save(RECORD)  # overwrite keeps the mode
    assert stat.S_IMODE(os.stat(store.path).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(store.path.parent).st_mode) == 0o700


def test_any_store_skips_broken_keyring(tmp_path):
    file_store = FileStore(tmp_path / "t.json")
    file_store.save(RECORD)
    store = AnyStore([KeyringStore(fail.Keyring()), file_store])
    assert store.load() is not None
    store.delete()
    assert file_store.load() is None


def test_env_token_wins_and_needs_app_url(tmp_path):
    store = FileStore(tmp_path / "t.json")
    store.save(RECORD)
    env = {"IRONDOME_ACCOUNT_TOKEN": "envtok", "IRONDOME_APP_URL": "https://ci.example.com"}
    session = resolve_session(env, store, 100.0)
    assert (session.token.reveal(), session.app_url, session.from_env) == (
        "envtok", "https://ci.example.com", True)
    with pytest.raises(CheckError) as error:
        resolve_session({"IRONDOME_ACCOUNT_TOKEN": "envtok"}, store, 100.0)
    assert error.value.code == ExitCode.INVALID_INPUT


def test_missing_or_expired_stored_token_is_auth_failure(tmp_path):
    store = FileStore(tmp_path / "t.json")
    for _ in range(2):
        with pytest.raises(CheckError) as error:
            resolve_session({}, store, 5000.0)
        assert error.value.code == ExitCode.AUTH_FAILURE
        assert "irondome-cli login" in error.value.message
        store.save(RECORD)  # now present but expired at 2000
