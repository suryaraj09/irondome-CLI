import json
import re

import httpx
import pytest
from typer.testing import CliRunner

from irondome_cli import account_commands
from irondome_cli.account_client import HttpAccountClient
from irondome_cli.cli import app
from irondome_cli.outcome import ExitCode
from irondome_cli.secret import Secret
from irondome_cli.token_store import TokenRecord

runner = CliRunner()
APP = "https://app.example.com"
TOKEN = "tok_SECRET_abc123"
NEW_KEY = "dome_acct_v1.payload.signature"
KEY_ID = "ab" * 16
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def plain(text: str) -> str:
    return _ANSI.sub("", text)


class MemoryStore:
    def __init__(self, record=None):
        self.record = record
        self.deleted = 0

    def load(self):
        return self.record

    def save(self, record):
        self.record = record

    def delete(self):
        self.deleted += 1
        self.record = None


class Server:
    """Routes (METHOD, path) -> (status, body) or an exception, and records requests."""

    def __init__(self):
        self.routes: dict[tuple[str, str], object] = {}
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        result = self.routes.get((request.method, request.url.path), (404, {}))
        if isinstance(result, Exception):
            raise result
        status, body, *rest = result
        return httpx.Response(status, json=body, headers=rest[0] if rest else None)

    def count(self, method: str, path: str) -> int:
        return sum(1 for r in self.requests if (r.method, r.url.path) == (method, path))


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch):
    for name in ("IRONDOME_ACCOUNT_TOKEN", "IRONDOME_APP_URL"):
        monkeypatch.delenv(name, raising=False)
    server = Server()
    store = MemoryStore(TokenRecord(APP, Secret(TOKEN), 9e12))
    monkeypatch.setattr(
        account_commands,
        "make_client",
        lambda url, token: HttpAccountClient(url, token, transport=httpx.MockTransport(server)),
    )
    monkeypatch.setattr(account_commands, "make_store", lambda kind: store)
    monkeypatch.setattr(account_commands, "_stdin_is_tty", lambda: False)
    server.store = store
    return server


ME = {
    "user": {"id": "u1", "email": "a@example.com", "name": "Ann", "email_verified": True},
    "account": {"id": "acc", "name": "Acme", "plan": "pro"},
    "public_origin": APP,
    "api_endpoint": "https://api.example.com",
    "capabilities": {"keys": True},
}
USAGE = {"plan": "pro", "period": "2026-12", "used": 40, "limit": None, "remaining": None,
         "reset_at": 1798761600, "daily": []}
KEYS = {"keys": [{"id": KEY_ID, "name": "ci", "tier": "pro", "prefix": "dome_acct",
                  "status": "active", "created_at": 1700000000, "expires_at": None,
                  "revoked_at": None}]}


def no_leak(result):
    assert TOKEN not in result.stdout + result.stderr


def test_whoami_human_and_json(env):
    env.routes[("GET", "/api/me")] = (200, ME)
    human = runner.invoke(app, ["whoami"])
    assert human.exit_code == 0
    assert "a@example.com" in human.stdout and "Acme" in human.stdout and "pro" in human.stdout
    data = json.loads(runner.invoke(app, ["--json", "whoami"]).stdout)
    assert data["email"] == "a@example.com" and data["plan"] == "pro"
    assert env.requests[0].headers["authorization"] == f"Bearer {TOKEN}"
    no_leak(human)


def test_account_shows_capabilities(env):
    env.routes[("GET", "/api/me")] = (200, ME)
    result = runner.invoke(app, ["account"])
    assert "keys: True" in result.stdout
    assert json.loads(runner.invoke(app, ["--json", "account"]).stdout)["capabilities"] == {
        "keys": True}


def test_usage_human_json_and_period(env):
    env.routes[("GET", "/api/usage")] = (200, USAGE)
    human = runner.invoke(app, ["usage", "--period", "2026-12"])
    assert human.exit_code == 0
    assert "Used:      40" in human.stdout and "unlimited" in human.stdout
    assert "2026-12-31" in human.stdout or "2027-01-01" in human.stdout
    assert env.requests[0].url.params["period"] == "2026-12"
    assert json.loads(runner.invoke(app, ["--json", "usage"]).stdout)["used"] == 40


def test_bad_period_is_rejected_without_request(env):
    result = runner.invoke(app, ["usage", "--period", "2026-13"])
    assert result.exit_code == ExitCode.INVALID_INPUT
    assert env.requests == []


def test_keys_list(env):
    env.routes[("GET", "/api/keys")] = (200, KEYS)
    human = runner.invoke(app, ["keys", "list"])
    assert KEY_ID in human.stdout and "ci" in human.stdout and "2023-11-14" in human.stdout
    assert json.loads(runner.invoke(app, ["--json", "keys", "list"]).stdout) == KEYS
    env.routes[("GET", "/api/keys")] = (200, {"keys": []})
    assert "No API keys" in runner.invoke(app, ["keys", "list"]).stdout


def test_not_logged_in(env):
    env.store.record = None
    result = runner.invoke(app, ["whoami"])
    assert result.exit_code == ExitCode.AUTH_FAILURE
    assert "irondome-cli login" in result.stderr and env.requests == []


def test_env_token_is_used_and_beats_store(env):
    env.routes[("GET", "/api/me")] = (200, ME)
    result = runner.invoke(
        app, ["whoami"],
        env={"IRONDOME_ACCOUNT_TOKEN": "envtok", "IRONDOME_APP_URL": "https://ci.example.com"},
    )
    assert result.exit_code == 0
    assert env.requests[0].headers["authorization"] == "Bearer envtok"
    assert env.requests[0].url.host == "ci.example.com"


@pytest.mark.parametrize(
    ("status", "body", "code", "text"),
    [
        (401, {"error": {"code": "unauthorized"}}, ExitCode.AUTH_FAILURE, "irondome-cli login"),
        (403, {"error": {"code": "reauthentication_required"}}, ExitCode.AUTH_FAILURE, "login"),
        (429, {"error": {"code": "rate_limited"}}, ExitCode.RATE_LIMITED, "Rate limited"),
        (500, {}, ExitCode.API_FAILURE, "failed"),
    ],
)
def test_error_exit_codes(env, status, body, code, text):
    env.routes[("GET", "/api/me")] = (status, {**body, "echo": f"{TOKEN} a@example.com"})
    result = runner.invoke(app, ["whoami"])
    assert result.exit_code == code
    assert text in result.stderr
    no_leak(result)
    assert "a@example.com" not in result.stderr


@pytest.mark.parametrize("error", [httpx.ConnectError("x"), httpx.ReadTimeout("x")])
def test_network_errors_are_api_failures(env, error):
    env.routes[("GET", "/api/me")] = error
    result = runner.invoke(app, ["whoami"])
    assert result.exit_code == ExitCode.API_FAILURE
    assert "Traceback" not in result.stderr


def test_redirect_never_reaches_another_host(env):
    class Redirecting(Server):
        def __call__(self, request):
            self.requests.append(request)
            return httpx.Response(307, headers={"location": "https://evil.example.net/"})

    server = Redirecting()
    account_commands.make_client = lambda url, token: HttpAccountClient(
        url, token, transport=httpx.MockTransport(server))
    result = runner.invoke(app, ["whoami"])
    assert result.exit_code == ExitCode.API_FAILURE
    assert [r.url.host for r in server.requests] == ["app.example.com"]


# keys create

def test_create_shows_key_once_and_never_persists(env):
    body = {"id": KEY_ID, "name": "ci", "tier": "pro", "status": "active", "api_key": NEW_KEY,
            "endpoint": "https://api.example.com", "shown_once": True}
    env.routes[("POST", "/api/keys")] = (201, body)
    result = runner.invoke(app, ["keys", "create", "--name", "ci", "--expires-days", "30"])
    assert result.exit_code == 0
    assert result.stdout.strip() == NEW_KEY
    assert "will not be shown again" in result.stderr and NEW_KEY not in result.stderr
    assert json.loads(env.requests[0].content) == {"name": "ci", "expires_in_days": 30}
    assert NEW_KEY not in repr(env.store.record)
    as_json = runner.invoke(app, ["--json", "keys", "create", "--name", "ci"])
    assert json.loads(as_json.stdout)["api_key"] == NEW_KEY


@pytest.mark.parametrize(
    "outcome", [(503, {"error": {"code": "key_policy_unavailable"}}), httpx.ReadTimeout("t"),
                httpx.ConnectError("c"), (500, {})]
)
def test_create_never_retries_and_reports_unknown(env, outcome):
    env.routes[("POST", "/api/keys")] = outcome
    result = runner.invoke(app, ["keys", "create", "--name", "ci"])
    assert result.exit_code == ExitCode.API_FAILURE
    assert env.count("POST", "/api/keys") == 1
    assert "unknown whether the key was created" in plain(result.stderr)
    assert "irondome-cli keys list" in result.stderr


def test_create_definite_rejection_is_not_unknown(env):
    env.routes[("POST", "/api/keys")] = (403, {"error": {"code": "reauthentication_required"}})
    result = runner.invoke(app, ["keys", "create", "--name", "ci"])
    assert result.exit_code == ExitCode.AUTH_FAILURE
    assert "unknown" not in result.stderr


def test_create_503_not_configured_is_definite_not_unknown(env):
    env.routes[("POST", "/api/keys")] = (503, {"error": {"code": "key_management_not_configured"}})
    result = runner.invoke(app, ["keys", "create", "--name", "ci"])
    assert result.exit_code == ExitCode.API_FAILURE
    assert "unknown" not in result.stderr and "not configured" in result.stderr


def test_create_json_redacts_everything_but_the_new_key(env):
    leak = "dome_acct_v1.leakpay.leaksig"
    body = {"id": KEY_ID, "name": f"n {leak}", "api_key": NEW_KEY}
    env.routes[("POST", "/api/keys")] = (201, body)
    result = runner.invoke(app, ["--json", "keys", "create", "--name", "ci"])
    body = json.loads(result.stdout)
    assert body["api_key"] == NEW_KEY and "leakpay" not in result.stdout
    assert "leakpay" not in result.stderr


def test_create_503_with_retry_after_stays_unknown_but_carries_the_hint(env):
    env.routes[("POST", "/api/keys")] = (503, {}, {"Retry-After": "30"})
    result = runner.invoke(app, ["keys", "create", "--name", "ci"])
    assert result.exit_code == ExitCode.RATE_LIMITED
    assert env.count("POST", "/api/keys") == 1
    assert "unknown whether the key was created" in plain(result.stderr)
    assert "retry after 30 seconds" in plain(result.stderr)


def test_whoami_503_with_retry_after_is_rate_limited(env):
    env.routes[("GET", "/api/me")] = (503, {}, {"Retry-After": "12"})
    result = runner.invoke(app, ["whoami"])
    assert result.exit_code == ExitCode.RATE_LIMITED
    assert "retry after 12 seconds" in plain(result.stderr)


def test_create_json_and_note_mask_emails(env):
    body = {"id": KEY_ID, "name": "ci bob@example.com", "api_key": NEW_KEY}
    env.routes[("POST", "/api/keys")] = (201, body)
    for args in (["--json", "keys", "create", "--name", "x"], ["keys", "create", "--name", "x"]):
        result = runner.invoke(app, args)
        assert result.exit_code == 0
        assert "bob@example.com" not in result.stdout + result.stderr


def test_create_validates_input_before_request(env):
    for args in (["--name", " "], ["--name", "x", "--expires-days", "0"]):
        assert runner.invoke(app, ["keys", "create", *args]).exit_code == ExitCode.INVALID_INPUT
    assert env.requests == []


def test_key_shaped_text_in_an_error_is_redacted(env):
    import io

    from irondome_cli.outcome import Failure
    from irondome_cli.output import present

    err = io.StringIO()
    present(Failure(ExitCode.API_FAILURE, f"boom {NEW_KEY}"), as_json=False, stdout=io.StringIO(),
            stderr=err, secrets=[Secret(NEW_KEY)])
    assert NEW_KEY not in err.getvalue()


# keys revoke

REVOKED = (202, {"id": KEY_ID, "status": "revocation_pending",
                 "propagation_notice": "Takes up to 5 minutes."})


def test_revoke_with_yes(env):
    env.routes[("DELETE", f"/api/keys/{KEY_ID}")] = REVOKED
    result = runner.invoke(app, ["keys", "revoke", KEY_ID, "--yes"])
    assert result.exit_code == 0
    assert "revocation_pending" in result.stdout and "Takes up to 5 minutes." in result.stdout


@pytest.mark.parametrize(
    "outcome", [(503, {}), (500, {}), httpx.ReadTimeout("t"), httpx.ConnectError("c")]
)
def test_revoke_ambiguous_failure_says_unknown_and_points_to_list(env, outcome):
    env.routes[("DELETE", f"/api/keys/{KEY_ID}")] = outcome
    result = runner.invoke(app, ["keys", "revoke", KEY_ID, "--yes"])
    assert result.exit_code == ExitCode.API_FAILURE
    assert "unknown whether the key was revoked" in plain(result.stderr)
    assert "irondome-cli keys list" in result.stderr


@pytest.mark.parametrize("bad", ["ABC", "A" * 32, "../me", "z" * 32])
def test_revoke_bad_id_sends_nothing(env, bad):
    result = runner.invoke(app, ["keys", "revoke", bad, "--yes"])
    assert result.exit_code == ExitCode.INVALID_INPUT
    assert env.requests == []


def test_revoke_non_tty_without_yes_refuses(env):
    result = runner.invoke(app, ["keys", "revoke", KEY_ID])
    assert result.exit_code == ExitCode.INVALID_INPUT and "--yes" in result.stderr
    assert env.requests == []


def test_revoke_interactive_yes_and_no(env, monkeypatch):
    monkeypatch.setattr(account_commands, "_stdin_is_tty", lambda: True)
    env.routes[("DELETE", f"/api/keys/{KEY_ID}")] = REVOKED
    no = runner.invoke(app, ["keys", "revoke", KEY_ID], input="n\n")
    assert no.exit_code == ExitCode.UNEXPECTED and env.requests == []
    assert "Cancelled" in no.stderr
    assert KEY_ID in no.stdout  # the prompt names the exact key
    yes = runner.invoke(app, ["keys", "revoke", KEY_ID], input="y\n")
    assert yes.exit_code == 0 and env.count("DELETE", f"/api/keys/{KEY_ID}") == 1


# login / logout

def test_login_stores_token_and_never_prints_it(env, monkeypatch):
    env.store.record = None
    env.routes[("POST", "/api/auth/device/code")] = (200, {
        "device_code": "dev", "user_code": "ABCD-EFGH", "verification_uri": f"{APP}/device",
        "verification_uri_complete": f"{APP}/device?c=1", "expires_in": 600, "interval": 5})
    answers = iter([(400, {"error": {"code": "authorization_pending"}}),
                    (200, {"access_token": TOKEN, "token_type": "Bearer", "expires_in": 3600})])

    def token_route(request):
        return next(answers)

    class Routed(Server):
        def __call__(self, request):
            if request.url.path == "/api/auth/device/token":
                self.requests.append(request)
                status, body = token_route(request)
                return httpx.Response(status, json=body)
            return super().__call__(request)

    server = Routed()
    server.routes = env.routes
    monkeypatch.setattr(
        account_commands, "make_client",
        lambda url, token: HttpAccountClient(url, token, transport=httpx.MockTransport(server)))
    clock = [1000.0]
    monkeypatch.setattr(account_commands, "_clock", lambda: clock[0])
    monkeypatch.setattr(account_commands, "_sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    opened: list[str] = []
    monkeypatch.setattr(account_commands, "_open_browser", opened.append)
    result = runner.invoke(app, ["login", "--app-url", APP])
    assert result.exit_code == 0, result.stderr
    assert "ABCD-EFGH" in result.stderr and "ABCD-EFGH" not in result.stdout
    no_leak(result)
    assert env.store.record.access_token.reveal() == TOKEN
    assert env.store.record.expires_at == 1010.0 + 3600
    assert opened == [f"{APP}/device?c=1"]
    as_json = runner.invoke(app, ["--json", "login", "--app-url", APP, "--no-browser"])
    no_leak(as_json)


def test_login_rejects_bad_app_url_and_store(env):
    assert runner.invoke(app, ["login", "--app-url", "http://evil.com"]).exit_code == 2
    assert runner.invoke(app, ["login"]).exit_code == 2
    assert runner.invoke(app, ["login", "--app-url", APP, "--store", "x"]).exit_code == 2
    assert env.requests == []


def test_login_uses_env_app_url(env, monkeypatch):
    result = runner.invoke(app, ["login"], env={"IRONDOME_APP_URL": "ftp://x"})
    assert result.exit_code == ExitCode.INVALID_INPUT


def test_logout_signs_out_and_deletes(env):
    env.routes[("POST", "/api/auth/sign-out")] = (200, {})
    result = runner.invoke(app, ["logout"])
    assert result.exit_code == 0 and env.store.record is None
    assert "Signed out on the server" in result.stdout
    assert env.requests[0].headers["authorization"] == f"Bearer {TOKEN}"
    no_leak(result)


def test_logout_deletes_even_if_server_fails(env):
    env.routes[("POST", "/api/auth/sign-out")] = httpx.ConnectError("down")
    result = runner.invoke(app, ["--json", "logout"])
    assert result.exit_code == 0 and env.store.record is None
    assert json.loads(result.stdout) == {"local_token_deleted": True, "signed_out_remotely": False}


def test_logout_when_not_logged_in(env):
    env.store.record = None
    result = runner.invoke(app, ["logout"])
    assert result.exit_code == 0 and "No stored login" in result.stdout and env.requests == []


def test_logout_mentions_env_token(env):
    env.store.record = None
    result = runner.invoke(app, ["logout"], env={"IRONDOME_ACCOUNT_TOKEN": "x"})
    assert "IRONDOME_ACCOUNT_TOKEN" in result.stdout


def test_help_lists_account_commands():
    out = plain(runner.invoke(app, ["--help"]).stdout)
    for name in ("login", "logout", "whoami", "account", "usage", "keys"):
        assert name in out
