import pytest

from irondome_cli.account_client import DeviceFlowError
from irondome_cli.email_check import CheckError
from irondome_cli.login_flow import run_login
from irondome_cli.outcome import ExitCode

CODE = {
    "device_code": "dev123",
    "user_code": "ABCD-EFGH",
    "verification_uri": "https://app.example.com/device",
    "verification_uri_complete": "https://app.example.com/device?user_code=ABCD-EFGH",
    "expires_in": 600,
    "interval": 5,
}


class FakeClient:
    def __init__(self, script, code=CODE):
        self.script = list(script)
        self.code = code
        self.polls = 0

    def request_device_code(self):
        return self.code

    def poll_device_token(self, device_code):
        assert device_code == "dev123"
        self.polls += 1
        step = self.script.pop(0)
        if isinstance(step, str):
            raise DeviceFlowError(step)
        return step


class Env:
    def __init__(self):
        self.now = 1000.0
        self.sleeps: list[float] = []
        self.said: list[str] = []
        self.opened: list[str] = []

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

    def run(self, client, open_browser=True):
        return run_login(
            client,
            app_url="https://app.example.com",
            open_browser=open_browser,
            say=self.said.append,
            sleep=self.sleep,
            clock=lambda: self.now,
            opener=self.opened.append,
        )


GRANT = {"access_token": "tok_abc", "expires_in": 3600}


def test_pending_then_success():
    env = Env()
    grant = env.run(FakeClient(["authorization_pending", GRANT]))
    assert grant.access_token.reveal() == "tok_abc" and grant.expires_in == 3600
    assert env.sleeps == [5, 5]
    assert any("ABCD-EFGH" in line and "/device" in line for line in env.said)
    assert env.opened == [CODE["verification_uri_complete"]]
    assert not any("tok_abc" in line for line in env.said)


def test_no_browser_does_not_open():
    env = Env()
    env.run(FakeClient([GRANT]), open_browser=False)
    assert env.opened == []


def test_unsafe_complete_uri_is_not_opened():
    env = Env()
    env.run(FakeClient([GRANT], {**CODE, "verification_uri_complete": "file:///etc/passwd"}))
    assert env.opened == []


def test_slow_down_adds_five_seconds():
    env = Env()
    env.run(FakeClient(["slow_down", "authorization_pending", GRANT]))
    assert env.sleeps == [5, 10, 10]


@pytest.mark.parametrize("code", ["expired_token", "access_denied", "invalid_grant"])
def test_terminal_errors_stop_polling(code):
    client = FakeClient([code, GRANT])
    with pytest.raises(CheckError) as error:
        Env().run(client)
    assert error.value.code == ExitCode.AUTH_FAILURE
    assert client.polls == 1


def test_overall_timeout():
    env = Env()
    client = FakeClient(["authorization_pending"] * 1000)
    with pytest.raises(CheckError, match="Timed out"):
        env.run(client)
    assert env.now >= 1000.0 + 600
    assert client.polls < 130


def test_malformed_device_code_response():
    with pytest.raises(CheckError) as error:
        Env().run(FakeClient([], {"user_code": "x"}))
    assert error.value.code == ExitCode.API_FAILURE


def test_login_link_on_another_host_is_neither_shown_nor_opened():
    hostile = {
        **CODE,
        "verification_uri": "https://evil.example.net/device",
        "verification_uri_complete": "https://evil.example.net/device?user_code=ABCD-EFGH",
    }
    env = Env()
    env.run(FakeClient([GRANT], code=hostile))
    assert env.opened == []
    shown = " ".join(env.said)
    assert "evil.example.net" not in shown
    assert "https://app.example.com/device" in shown  # falls back to the configured app


def test_same_host_link_is_opened_and_other_ports_are_not():
    env = Env()
    env.run(FakeClient([GRANT]))
    assert env.opened == [CODE["verification_uri_complete"]]
    other_port = {**CODE, "verification_uri_complete": "https://app.example.com:8443/device?x=1"}
    env2 = Env()
    env2.run(FakeClient([GRANT], code=other_port))
    assert env2.opened == []


def test_server_timings_are_clamped_and_non_finite_values_ignored():
    env = Env()
    env.run(FakeClient(["authorization_pending", GRANT], code={**CODE, "interval": 10**9}))
    assert env.sleeps[0] == 60.0  # never longer than a minute between polls
    env2 = Env()
    env2.run(FakeClient([GRANT], code={**CODE, "interval": float("inf")}))
    assert env2.sleeps[0] == 60.0  # infinity means the longest allowed, not a hang or a crash
    env3 = Env()
    env3.run(FakeClient([GRANT], code={**CODE, "interval": float("nan"), "expires_in": "x"}))
    assert env3.sleeps[0] == 5.0  # not a number at all: the default
    huge = Env()
    with pytest.raises(CheckError):
        huge.run(FakeClient(["authorization_pending"] * 400, code={**CODE, "expires_in": 10**12}))
    assert sum(huge.sleeps) <= 900 + 60  # gives up after at most 15 minutes


def test_huge_json_integers_are_clamped_not_a_crash():
    env = Env()
    env.run(FakeClient([GRANT], code={**CODE, "interval": 10**400, "expires_in": 10**400}))
    assert env.sleeps[0] == 60.0
    env2 = Env()
    env2.run(FakeClient([GRANT], code={**CODE, "interval": -(10**400)}))
    assert env2.sleeps[0] == 1.0


def test_link_with_embedded_credentials_is_not_shown():
    env = Env()
    userinfo = {**CODE, "verification_uri": "https://user:pw@app.example.com/device"}
    env.run(FakeClient([GRANT], code=userinfo))
    assert "user:pw" not in " ".join(env.said)
