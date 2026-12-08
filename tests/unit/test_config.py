from pathlib import Path

from irondome_cli import config, sunrise


def test_default_dir_follows_xdg_config_home(tmp_path):
    env = {"XDG_CONFIG_HOME": str(tmp_path)}
    assert config.default_config_dir(env) == tmp_path / "irondome-cli"
    assert config.config_file(env) == tmp_path / "irondome-cli" / "config.json"


def test_load_reads_a_json_object(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"animation": false}', encoding="utf-8")
    assert config.load(path=path) == {"animation": False}


def test_missing_or_malformed_config_is_empty_never_an_error(tmp_path):
    assert config.load(path=Path("/nonexistent/config.json")) == {}
    path = tmp_path / "config.json"
    for broken in ("", "nope", "[1, 2]", '"text"'):
        path.write_text(broken, encoding="utf-8")
        assert config.load(path=path) == {}


def test_maybe_play_gate(monkeypatch):
    played = []
    monkeypatch.setattr(sunrise, "play", lambda: played.append(1))
    monkeypatch.setattr(sunrise, "should_animate", lambda no_anim: not no_anim)
    sunrise.maybe_play(False, json_output=False, no_color=False)
    assert played == [1]
    sunrise.maybe_play(True, json_output=False, no_color=False)  # --no-anim
    sunrise.maybe_play(False, json_output=True, no_color=False)  # --json
    sunrise.maybe_play(False, json_output=False, no_color=True)  # --no-color
    assert played == [1]
