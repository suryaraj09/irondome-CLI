import irondome
import pytest

from irondome_cli.health import ProbeError, Status
from irondome_cli.sdk_health import check_sdk, probe_health


class FakeClient:
    instances: list["FakeClient"] = []
    raises: Exception | None = None

    def __init__(self, key: str, **options):
        self.key, self.closed, self.timeout = key, False, None
        FakeClient.instances.append(self)

    def warmup(self, *, timeout=None):
        self.timeout = timeout
        if FakeClient.raises:
            raise FakeClient.raises
        return irondome.HealthResult()

    def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def fake_client(monkeypatch: pytest.MonkeyPatch):
    FakeClient.instances, FakeClient.raises = [], None
    monkeypatch.setattr(irondome, "Client", FakeClient)


def test_sdk_check_reports_installed_version():
    check = check_sdk()
    assert check.status is Status.OK and "irondome-sdk" in check.detail


def test_probe_succeeds_closes_client_and_never_uses_a_real_key():
    probe_health(2.5)
    client = FakeClient.instances[0]
    assert client.closed and client.timeout == 2.5 and client.key == "doctor-placeholder-key"


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (irondome.TimeoutError("t"), "timed out"),
        (irondome.TransportError("t"), "Could not reach"),
        (irondome.ProtocolError("t"), "unexpected response"),
    ],
)
def test_probe_maps_sdk_failures_to_fixed_messages_and_still_closes(error, message):
    FakeClient.raises = error
    with pytest.raises(ProbeError, match=message):
        probe_health(1)
    assert FakeClient.instances[0].closed
