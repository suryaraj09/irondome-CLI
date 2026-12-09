import io
import re
from pathlib import Path

from typer.testing import CliRunner

from irondome_cli import sunrise
from irondome_cli.cli import app

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


class Tty(io.StringIO):
    def isatty(self) -> bool:
        return True


NO_CONFIG = Path("/nonexistent/irondome-cli/config.json")


def allowed(**env):
    return sunrise.should_animate(
        env={"TERM": "xterm-256color", **env}, stdout=Tty(), config_path=NO_CONFIG
    )


def test_animates_on_a_plain_interactive_terminal():
    assert allowed() is True


def test_not_when_piped():
    piped = sunrise.should_animate(
        env={"TERM": "xterm"}, stdout=io.StringIO(), config_path=NO_CONFIG
    )
    assert piped is False


def test_not_when_no_color_is_set():
    assert allowed(NO_COLOR="1") is False
    assert allowed(NO_COLOR="") is True  # no-color.org: an empty value does not count


def test_not_on_dumb_terminal_or_ci():
    assert allowed(TERM="dumb") is False
    assert allowed(CI="true") is False


def test_not_when_the_user_opts_out():
    assert sunrise.should_animate(True, env={}, stdout=Tty(), config_path=NO_CONFIG) is False
    assert allowed(IRONDOME_NO_ANIM="1") is False


def test_config_file_can_turn_it_off(tmp_path):
    config = tmp_path / "config.json"
    env = {"TERM": "xterm"}

    def decide():
        return sunrise.should_animate(env=env, stdout=Tty(), config_path=config)

    assert decide() is True  # no file: on
    config.write_text('{"animation": false}', encoding="utf-8")
    assert decide() is False
    config.write_text('{"animation": true}', encoding="utf-8")
    assert decide() is True
    for broken in ("not json", "[]", '{"animation": "no"}', ""):
        config.write_text(broken, encoding="utf-8")
        assert decide() is True  # a bad config never breaks the CLI or turns it off


def rows_of(frame: str) -> list[str]:
    return frame.split("\r\n")[:-1]


def test_no_frame_draws_on_or_below_the_horizon():
    for shift in range(0, sunrise.start_shift() + 3):
        frame = sunrise.render_frame(shift)
        assert len(rows_of(frame)) == sunrise.HEIGHT  # the horizon is the bottom of the region
        drawn = sum(1 for ch in ANSI.sub("", frame) if ch.strip())
        expected = sum(
            1 for y, (_, cells) in enumerate(sunrise.ART)
            if cells and 0 <= y - sunrise.TOP_ROW + shift < sunrise.HEIGHT
            for _, colour in cells if colour
        )
        assert drawn == expected


def test_fully_hidden_at_the_start():
    assert not ANSI.sub("", sunrise.render_frame(sunrise.start_shift())).strip()


def test_final_frame_is_the_whole_dome_at_the_top_left():
    text = [ANSI.sub("", row) for row in rows_of(sunrise.render_frame(0))]
    total = sum(1 for row in text for ch in row if ch.strip())
    assert total == sum(1 for _, cells in sunrise.ART for _, colour in cells if colour) == 360
    assert text[-1].strip() != ""  # the flat bottom edge sits on the last row, at the horizon
    assert text[0].strip() != ""  # no blank rows above the sun
    assert min(len(row) - len(row.lstrip()) for row in text if row.strip()) == 0  # flush left


def test_colour_modes():
    assert "38;2;255;255;0" in sunrise.render_frame(0, truecolor=True)
    assert "38;5;226" in sunrise.render_frame(0, truecolor=False)  # #ffff00 -> xterm 226
    assert sunrise.to_xterm256("#ff0000") == 196
    assert sunrise.supports_truecolor({"COLORTERM": "24bit"})
    assert not sunrise.supports_truecolor({"COLORTERM": ""})


def test_play_skips_a_small_terminal_and_draws_nothing():
    out = io.StringIO()
    assert sunrise.play(out=out, size=(79, 24), env={}) is False
    assert sunrise.play(out=out, size=(80, 23), env={}) is False
    assert out.getvalue() == ""


def test_play_restores_cursor_and_colours_even_on_ctrl_c():
    out = io.StringIO()

    def interrupt(_seconds):
        raise KeyboardInterrupt

    try:
        sunrise.play(out=out, size=(80, 24), env={}, sleep=interrupt, clock=lambda: 0.0)
    except KeyboardInterrupt:
        pass
    else:  # pragma: no cover
        raise AssertionError("Ctrl+C must propagate")
    written = out.getvalue()
    assert written.startswith("\x1b[?25l")
    assert written.endswith("\x1b[?25h")
    assert "\x1b[0m" in written[-30:]


def test_play_runs_every_frame_and_holds_the_last():
    out, sleeps = io.StringIO(), []
    now = [0.0]
    sunrise.play(
        seconds=1.0, fps=10, hold=0.3, out=out, size=(80, 24), env={},
        sleep=lambda s: (sleeps.append(s), now.__setitem__(0, now[0] + s)),
        clock=lambda: now[0],
    )
    assert sleeps[-1] == 0.3
    assert out.getvalue().count(f"\x1b[{sunrise.HEIGHT}A") == 10  # one rewind per frame
    assert not out.getvalue().rstrip().endswith("\x1b[J")  # the sun stays on screen
    assert abs(sum(sleeps[:-1]) - 0.9) < 1e-9  # frames paced at 10 fps over 9 intervals


def test_cli_piped_emits_no_escape_codes_and_never_animates():
    result = CliRunner().invoke(app, ["--version"])
    assert "\x1b" not in result.stdout
    result = CliRunner().invoke(app, ["--no-anim", "--help"])
    assert result.exit_code == 0 and "--no-anim" in ANSI.sub("", result.stdout)


def test_explicit_env_value_beats_the_config_file(tmp_path):
    config = tmp_path / "config.json"
    config.write_text('{"animation": false}', encoding="utf-8")

    def decide(**env):
        merged = {"TERM": "xterm", **env}
        return sunrise.should_animate(env=merged, stdout=Tty(), config_path=config)

    assert decide() is False  # file says off
    assert decide(IRONDOME_NO_ANIM="0") is True  # flag > env > file
    assert decide(IRONDOME_NO_ANIM="1") is False
