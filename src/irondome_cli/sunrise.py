"""Startup sunrise animation. Standard library only.

The art is embedded below as data (regenerate it with scripts/generate_sunrise.py), so there is
no file to ship or read at runtime. ``play`` rises the sun from behind the horizon; the horizon
is the first row below the art's flat bottom edge, and nothing is ever drawn on or below it.
The art is trimmed to its own bounds and drawn at the top-left of where the command starts.
"""

import os
import shutil
import sys
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TextIO

from irondome_cli import config

CANVAS_WIDTH = 80
CANVAS_HEIGHT = 24
NO_ANIM_ENV = "IRONDOME_NO_ANIM"

Cell = tuple[str, str]  # (character, "#rrggbb"); colour "" marks a blank cell inside a row

# BEGIN GENERATED ART (scripts/generate_sunrise.py)
HORIZON_ROW = 18
ART: tuple[tuple[int, tuple[Cell, ...]], ...] = (
    (0, ()),
    (0, ()),
    (0, ()),
    (0, ()),
    (0, ()),
    (0, ()),
    (33, (
        ('.', '#000000'), (';', '#cdcd00'), ('#', '#cdcd00'), ('#', '#ffff00'),
        ('#', '#ffff00'), ('#', '#ffff00'), ('#', '#ffff00'), ('#', '#ffff00'),
        ('#', '#ffff00'), ('#', '#ffff00'), ('#', '#ffff00'), ('#', '#ffff00'),
        ('+', '#cdcd00'), ('.', '#000000'),
    )),
    (30, (
        (':', '#7f7f7f'), ('+', '#cdcd00'), ('#', '#ffff00'), ('#', '#cdcd00'),
        ('#', '#ffff00'), ('#', '#ffff00'), ('#', '#ffff00'), ('#', '#ffff00'),
        ('#', '#ffff00'), ('#', '#ffff00'), ('#', '#ffff00'), ('#', '#ffff00'),
        ('#', '#ffff00'), ('#', '#cdcd00'), ('#', '#ffff00'), ('#', '#cdcd00'),
        ('#', '#ffff00'), ('#', '#cdcd00'), ('#', '#ffff00'), ('+', '#cdcd00'),
        ('.', '#000000'),
    )),
    (29, (
        ('#', '#cdcd00'), ('#', '#cdcd00'), ('#', '#cdcd00'), ('#', '#cdcd00'),
        ('#', '#cdcd00'), ('#', '#cdcd00'), ('#', '#cdcd00'), ('#', '#cdcd00'),
        ('#', '#cdcd00'), ('#', '#cdcd00'), ('#', '#cdcd00'), ('#', '#cdcd00'),
        ('#', '#cdcd00'), ('#', '#cdcd00'), ('#', '#cdcd00'), ('#', '#cdcd00'),
        ('#', '#cdcd00'), ('#', '#cdcd00'), ('#', '#cdcd00'), ('#', '#cdcd00'),
        ('#', '#cdcd00'), ('#', '#cdcd00'), ('*', '#cdcd00'),
    )),
    (27, (
        ('+', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), (':', '#cd0000'),
    )),
    (25, (
        (':', '#cd0000'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'), ('*', '#cdcd00'),
        ('*', '#cdcd00'), ('+', '#cdcd00'),
    )),
    (24, (
        ('.', '#000000'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
    )),
    (23, (
        ('.', '#000000'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'), ('+', '#cdcd00'),
        ('+', '#cdcd00'), (':', '#cd0000'),
    )),
    (23, (
        (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'),
        (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'),
        (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'),
        (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'),
        (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'),
        (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'),
        (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'),
        (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'), (';', '#ff0000'),
        (';', '#ff0000'), (';', '#ff0000'),
    )),
    (22, (
        ('.', '#cd0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
    )),
    (22, (
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
        (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'), (':', '#ff0000'),
    )),
    (22, (
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
    )),
    (22, (
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'), ('.', '#ff0000'),
        ('.', '#cd0000'),
    )),
)
# END GENERATED ART

# The drawn region: the art's own bounding box (the canvas margins are not drawn).
_INKED = [(y, x0) for y, (x0, cells) in enumerate(ART) if cells]
TOP_ROW = min((y for y, _ in _INKED), default=0)
LEFT_COL = min((x0 for _, x0 in _INKED), default=0)
HEIGHT = max(0, HORIZON_ROW - TOP_ROW)  # rows the animation occupies, horizon at the bottom

_ESC = "\x1b"
_RESET = f"{_ESC}[0m"
_HIDE_CURSOR = f"{_ESC}[?25l"
_SHOW_CURSOR = f"{_ESC}[?25h"
_TRUTHY = {"1", "true", "yes", "on"}
_FALSY = {"0", "false", "no", "off"}


def should_animate(
    no_anim: bool = False,
    *,
    env: Mapping[str, str] | None = None,
    stdout: TextIO | None = None,
    config_path: Path | None = None,
) -> bool:
    """False for anything but an interactive colour terminal the user has not opted out of."""
    env = os.environ if env is None else env
    stream = sys.stdout if stdout is None else stdout
    if no_anim:
        return False
    opt_out = env.get(NO_ANIM_ENV, "").strip().lower()
    if opt_out in _TRUTHY:
        return False
    if env.get("NO_COLOR"):  # no-color.org: set and non-empty
        return False
    if env.get("TERM") == "dumb":
        return False
    if env.get("CI"):
        return False
    # flag > environment variable > config file: an explicit IRONDOME_NO_ANIM=0 beats the file
    if opt_out not in _FALSY and not animation_enabled_in_config(env, config_path):
        return False
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):  # no isatty, or a closed stream
        return False


def animation_enabled_in_config(env: Mapping[str, str], path: Path | None = None) -> bool:
    """Reads ``{"animation": false}`` from the config file. Anything else is on."""
    return config.load(env, path).get("animation") is not False


def maybe_play(no_anim: bool, *, json_output: bool, no_color: bool) -> None:
    """The command-line gate: play once, only for human output on an interactive terminal."""
    if json_output or no_color:  # machine-readable or colourless output never gets the intro
        return
    if should_animate(no_anim):
        play()


def supports_truecolor(env: Mapping[str, str]) -> bool:
    return env.get("COLORTERM", "").lower() in {"truecolor", "24bit"}


def _rgb(colour: str) -> tuple[int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


_CUBE = (0, 95, 135, 175, 215, 255)


def to_xterm256(colour: str) -> int:
    """Nearest xterm-256 palette index (6x6x6 cube or greyscale ramp) by RGB distance."""
    r, g, b = _rgb(colour)

    def distance(candidate: tuple[int, int, int]) -> int:
        return sum((a - c) ** 2 for a, c in zip((r, g, b), candidate, strict=True))

    best_index, best_distance = 16, float("inf")
    for ri, rv in enumerate(_CUBE):
        for gi, gv in enumerate(_CUBE):
            for bi, bv in enumerate(_CUBE):
                d = distance((rv, gv, bv))
                if d < best_distance:
                    best_index, best_distance = 16 + 36 * ri + 6 * gi + bi, d
    for step in range(24):
        level = 8 + 10 * step
        d = distance((level, level, level))
        if d < best_distance:
            best_index, best_distance = 232 + step, d
    return best_index


def _colour_code(colour: str, truecolor: bool) -> str:
    if truecolor:
        r, g, b = _rgb(colour)
        return f"{_ESC}[38;2;{r};{g};{b}m"
    return f"{_ESC}[38;5;{to_xterm256(colour)}m"


def smoothstep(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def start_shift() -> int:
    """Rows to push the art down so that all of it is at or below the horizon."""
    return HEIGHT


def render_frame(shift: int, *, truecolor: bool = True) -> str:
    """One frame: HEIGHT lines, the art moved down ``shift`` rows and clipped at the horizon.

    Every line is rewritten in full (art, then erase-to-end-of-line), so a frame drawn over the
    previous one needs no screen clear. The art starts at column 0 of the first line.
    """
    lines = [[] for _ in range(HEIGHT)]  # type: list[list[str]]
    for y, (x0, cells) in enumerate(ART):
        row = y - TOP_ROW + shift
        if not cells or not 0 <= row < HEIGHT:  # above the region, or at/below the horizon
            continue
        out = lines[row]
        out.append(" " * (x0 - LEFT_COL))
        current = None
        for char, colour in cells:
            if not colour:
                out.append(" ")
                continue
            if colour != current:
                out.append(_colour_code(colour, truecolor))
                current = colour
            out.append(char)
        out.append(_RESET)
    return "".join(f"{''.join(parts)}{_ESC}[K\r\n" for parts in lines)


def build_frames(seconds: float, fps: int, *, truecolor: bool) -> list[str]:
    """All frames of the rise, precomputed. Eased vertical position, whole rows only."""
    count = max(2, round(seconds * fps))
    travel = start_shift()
    frames = []
    for i in range(count):
        eased = smoothstep(i / (count - 1))
        shift = round(travel * (1 - eased))
        frames.append(render_frame(shift, truecolor=truecolor))
    return frames


def play(
    seconds: float = 1.5,
    fps: int = 30,
    *,
    hold: float = 0.3,
    clear_after: bool = False,
    out: TextIO | None = None,
    env: Mapping[str, str] | None = None,
    size: tuple[int, int] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.perf_counter,
) -> bool:
    """Play the sunrise. ``seconds`` is the rise; the last frame is then held for ``hold``.

    Returns False without drawing if the terminal is smaller than 80x24 (or the art is missing).
    Redraws in place with relative cursor moves (no screen clear, scrollback untouched), hides
    the cursor, and always restores the cursor and colours, including on Ctrl+C. The sun stays
    where it landed, above the command's output; ``clear_after`` erases it instead.
    """
    stream = sys.stdout if out is None else out
    env = os.environ if env is None else env
    columns, rows = size if size is not None else tuple(shutil.get_terminal_size())
    if columns < CANVAS_WIDTH or rows < CANVAS_HEIGHT or HEIGHT == 0 or fps < 1:
        return False
    if os.name == "nt":
        os.system("")  # turns on ANSI escape processing in the Windows console

    height = HEIGHT
    frames = build_frames(seconds, fps, truecolor=supports_truecolor(env))
    rewind = f"{_ESC}[{height}A\r"
    reserved = False
    try:
        stream.write(_HIDE_CURSOR + "\r\n" * height)  # reserve room; scrolls if at the bottom
        reserved = True
        started = clock()
        for index, frame in enumerate(frames):
            wait = started + index / fps - clock()
            if wait > 0:
                sleep(wait)
            stream.write(rewind + frame)
            stream.flush()
        if hold > 0:
            sleep(hold)
    finally:
        tail = _RESET
        if reserved and clear_after:
            tail += f"{rewind}{_ESC}[J"
        stream.write(tail + _SHOW_CURSOR)
        stream.flush()
    return True
