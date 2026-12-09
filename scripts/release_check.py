"""Repeatable release checks: build, inspect the archives, scan them, install in a clean venv.

    python scripts/release_check.py            # the checks; the SDK git reference is a warning
    python scripts/release_check.py --release  # also fails on that reference (PyPI rejects it)
    python scripts/release_check.py --no-install  # skip the clean-venv install

Needs `build` and `twine` (pip install build twine) and network access: the build fetches its
backend and the install fetches dependencies. Standard library otherwise. Exit code 0 only
if every check passed. Nothing is uploaded anywhere.
"""

import argparse
import re
import subprocess
import sys
import tarfile
import tempfile
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Patterns that must never appear in a published archive.
SECRET_PATTERNS = {
    "IronDome key": re.compile(r"dome_[a-z]+_v\d+\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    "API secret": re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    "home path": re.compile(r"(/home/[a-z0-9_.-]+/|/Users/[A-Za-z0-9_. -]+/|C:\\Users\\)", re.I),
}
ESCAPE = "\x1b"


def scan_text(name: str, text: str) -> list[str]:
    """Findings for one file's text: a label and the file name, never the matched value."""
    return [f"{label} in {name}" for label, rx in SECRET_PATTERNS.items() if rx.search(text)]


def archive_members(path: Path):
    """Yield (name, text) for every text member of a wheel or sdist."""
    if path.suffix == ".whl":
        with zipfile.ZipFile(path) as zf:
            for name in zf.namelist():
                yield name, zf.read(name).decode("utf-8", errors="replace")
    else:
        with tarfile.open(path) as tf:
            for member in tf.getmembers():
                if member.isfile():
                    yield member.name, tf.extractfile(member).read().decode("utf-8", "replace")


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(  # fixed argument lists, no shell
        cmd, capture_output=True, text=True, check=False, timeout=600, **kwargs
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--release", action="store_true", help="fail on the git-pinned SDK reference"
    )
    parser.add_argument("--no-install", action="store_true", help="skip the clean-venv install")
    args = parser.parse_args(argv)
    failures: list[str] = []
    warnings: list[str] = []

    def check(ok: bool, label: str, detail: str = "") -> None:
        print(f"[{'ok' if ok else 'FAIL'}] {label}" + (f": {detail}" if detail and not ok else ""))
        if not ok:
            failures.append(label)

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "dist"
        build = run([sys.executable, "-m", "build", "--outdir", str(out), str(ROOT)])
        check(build.returncode == 0, "build wheel and sdist", build.stderr[-300:])
        wheels, sdists = sorted(out.glob("*.whl")), sorted(out.glob("*.tar.gz"))
        check(len(wheels) == 1 and len(sdists) == 1, "one wheel and one sdist")
        if failures:
            return _finish(failures, warnings)
        twine = run([sys.executable, "-m", "twine", "check", *map(str, (*wheels, *sdists))])
        check(twine.returncode == 0, "twine check", twine.stdout[-300:])

        names = [n for n, _ in archive_members(wheels[0])]
        stray = [n for n in names if not n.startswith(("irondome_cli/", "irondome_cli-"))]
        check(not stray, "wheel holds only the package and its metadata", ", ".join(stray))
        findings = [
            finding
            for archive in (*wheels, *sdists)
            for name, text in archive_members(archive)
            for finding in scan_text(name, text)
        ]
        check(not findings, "no secrets or local paths in the archives", "; ".join(findings[:5]))

        metadata = next(
            (text for name, text in archive_members(wheels[0]) if name.endswith("/METADATA")), ""
        )
        check(bool(metadata), "wheel has METADATA")
        direct = [
            line for line in metadata.splitlines()
            if line.startswith("Requires-Dist:") and " @ " in line
        ]
        if direct:
            note = "direct URL dependency (PyPI rejects it): " + direct[0].split(";")[0][:80]
            (failures if args.release else warnings).append(note)
            print(f"[{'FAIL' if args.release else 'warn'}] {note}")
        else:
            print("[ok] no direct URL dependencies")

        if not args.no_install:
            env = Path(tmp) / "venv"
            venv.EnvBuilder(with_pip=True).create(env)
            bin_dir = env / ("Scripts" if sys.platform == "win32" else "bin")
            install = run([str(bin_dir / "python"), "-m", "pip", "install", "-q", str(wheels[0])])
            check(
                install.returncode == 0,
                "wheel installs in a clean virtualenv",
                install.stderr[-300:],
            )
            cli = str(bin_dir / "irondome-cli")
            for cli_args in (["--version"], ["--help"], ["--no-anim", "doctor", "--offline"]):
                result = run([cli, *cli_args])
                piped_clean = ESCAPE not in result.stdout
                check(result.returncode == 0 and piped_clean, f"irondome-cli {' '.join(cli_args)}",
                      (result.stderr or result.stdout)[-200:])
    return _finish(failures, warnings)


def _finish(failures: list[str], warnings: list[str]) -> int:
    print(f"\n{len(failures)} failure(s), {len(warnings)} warning(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
