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
