import os
import stat
import sys

import httpx
import pytest

from irondome_cli import account_client, cli, config
from irondome_cli.account_client import HttpAccountClient, same_origin
from irondome_cli.account_commands import _day
from irondome_cli.email_check import CheckError
from irondome_cli.secret import Secret
from irondome_cli.token_store import FileStore, TokenRecord


def test_same_origin_compares_scheme_host_and_port():
    base = "https://app.example.com"
    assert same_origin("https://app.example.com/device?x=1", base)
    assert same_origin("https://app.example.com:443/device", base)
    assert not same_origin("https://app.example.com:8443/device", base)
    assert not same_origin("http://app.example.com/device", base)
    assert not same_origin("https://evil.example.com/device", base)
    assert not same_origin("https://app.example.com.evil.net/device", base)
    assert not same_origin("https://app.example.com:99999999/x", base)  # malformed port


def test_a_slow_drip_response_hits_the_total_timeout(monkeypatch):
    def handler(request):
        def chunks():
            for _ in range(50):
                yield b" "
        return httpx.Response(200, content=chunks())

    ticks = iter(range(0, 1000, 10))  # every look at the clock is 10 seconds later
    monkeypatch.setattr(account_client.time, "monotonic", lambda: next(ticks))
    client = HttpAccountClient(
        "https://app.example.com", Secret("t"), transport=httpx.MockTransport(handler)
    )
    with pytest.raises(CheckError) as caught:
        client.me()
    assert "timed out" in caught.value.message


def test_an_invalid_url_error_is_reported_not_crashed(monkeypatch):
    def handler(request):
        raise httpx.InvalidURL("bad")

    client = HttpAccountClient(
        "https://app.example.com", Secret("t"), transport=httpx.MockTransport(handler)
    )
    with pytest.raises(CheckError):
        client.me()


def test_a_server_date_outside_the_range_does_not_crash():
    assert _day(10**20) == "-"
    assert _day(float("nan")) == "-"
    assert _day(1796755092) == "2026-12-08"


def test_relative_xdg_config_home_is_ignored(tmp_path):
    relative = config.default_config_dir({"XDG_CONFIG_HOME": "relative/dir"})
    assert relative.is_absolute()
    absolute = config.default_config_dir({"XDG_CONFIG_HOME": str(tmp_path)})
    if sys.platform != "win32":
        assert absolute == tmp_path / "irondome-cli"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")
def test_token_file_is_private_atomic_and_leaves_no_temp_files(tmp_path):
    target = tmp_path / "cfg" / "account-token.json"
    store = FileStore(target)
    store.save(TokenRecord("https://app.example.com", Secret("tok-1"), 4102444800.0))
    store.save(TokenRecord("https://app.example.com", Secret("tok-2"), 4102444800.0))
    assert stat.S_IMODE(os.stat(target).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(target.parent).st_mode) == 0o700
    assert [p.name for p in target.parent.iterdir()] == ["account-token.json"]
    assert store.load().access_token.reveal() == "tok-2"


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks need privileges on Windows")
def test_a_planted_symlink_at_the_old_temp_name_is_not_followed(tmp_path):
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me", encoding="utf-8")
    target = tmp_path / "account-token.json"
    (tmp_path / "account-token.json.tmp").symlink_to(victim)
    FileStore(target).save(TokenRecord("https://app.example.com", Secret("tok"), 4102444800.0))
    assert victim.read_text(encoding="utf-8") == "keep me"


def test_crash_tracebacks_never_show_locals():
    assert cli.app.pretty_exceptions_show_locals is False


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")
def test_an_existing_folder_keeps_its_mode(tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    os.chmod(shared, 0o755)
    FileStore(shared / "account-token.json").save(
        TokenRecord("https://app.example.com", Secret("tok"), 4102444800.0)
    )
    assert stat.S_IMODE(os.stat(shared).st_mode) == 0o755


def test_a_failed_write_leaves_no_temp_file_and_reports_cleanly(tmp_path, monkeypatch):
    def boom(*_args):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(CheckError):
        FileStore(tmp_path / "t.json").save(
            TokenRecord("https://app.example.com", Secret("tok"), 4102444800.0)
        )
    assert list(tmp_path.iterdir()) == []
