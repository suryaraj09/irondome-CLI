"""User configuration: one small JSON file in the user config folder.

Today the only setting is ``animation`` (see ``sunrise``). Precedence for any setting is:
command-line flag, then environment variable, then this file, then the built-in default.
A missing, unreadable or malformed file is treated as empty and never an error.
"""

import json
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any


def default_config_dir(env: Mapping[str, str] | None = None) -> Path:
    env = os.environ if env is None else env
    if sys.platform == "win32" and env.get("APPDATA"):
        return Path(env["APPDATA"]) / "irondome-cli"
    base = env.get("XDG_CONFIG_HOME") or ""
    if not Path(base).is_absolute():  # the XDG spec says to ignore a relative value
        base = str(Path.home() / ".config")
    return Path(base) / "irondome-cli"


def config_file(env: Mapping[str, str] | None = None) -> Path:
    return default_config_dir(env) / "config.json"


def read(env: Mapping[str, str] | None = None, path: Path | None = None) -> dict[str, Any] | None:
    """The parsed settings, or None if the file is missing, unreadable or not a JSON object."""
    try:
        data = json.loads((path or config_file(env)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def load(env: Mapping[str, str] | None = None, path: Path | None = None) -> dict[str, Any]:
    return read(env, path) or {}
