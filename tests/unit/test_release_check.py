import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "release_check", Path(__file__).resolve().parents[2] / "scripts" / "release_check.py"
)
release_check = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(release_check)


def test_scan_flags_key_shaped_values_and_local_paths_without_echoing_them():
    fake_key = "dome_acct_v1." + "A" * 24 + "." + "B" * 24
    home = "/" + "home" + "/someone/project"  # built at runtime so the sdist scan stays clean
    findings = release_check.scan_text("pkg/mod.py", f"x = '{fake_key}'  # {home}")
    assert any("IronDome key" in f for f in findings)
    assert any("home path" in f for f in findings)
    assert all(fake_key not in f and "someone" not in f for f in findings)


def test_scan_passes_ordinary_source():
    clean = 'ENV_VAR = "IRONDOME_API_KEY"\n# dome_<kind>_v<N>.<payload>.<sig> is the key shape\n'
    assert release_check.scan_text("pkg/mod.py", clean) == []


def test_scan_flags_private_keys_and_tokens():
    pem = "-----BEGIN " + "PRIVATE KEY-----\nabc"
    assert release_check.scan_text("f", pem)
    assert release_check.scan_text("f", "token = ghp_" + "a" * 36)
