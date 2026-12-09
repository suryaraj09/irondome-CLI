# Release checklist (M7)

Status of every gate for the first release. Nothing here publishes anything: the last two steps
need the maintainers' explicit approval.

## Repeatable check

Run `python scripts/release_check.py` (needs `pip install build twine`) before every release build. It
builds the wheel and sdist, runs `twine check`, confirms the wheel holds only the package, scans both
archives for keys, private keys, tokens and local paths, and installs the wheel in a clean virtualenv.
`--release` also fails on the git-pinned SDK reference, which PyPI rejects, so it must pass before
publishing. Nothing is uploaded.

## Verified locally (2026-12-08)

| Gate | Result |
|---|---|
| Tests and lint | Full suite and `ruff` pass, also with `FORCE_COLOR=1` |
| CI matrix | Linux, Windows and macOS on Python 3.11 to 3.13, plus a build job (green on the open PRs) |
| Wheel and sdist build | Both build; `twine check` passes on both |
| Contents | The wheel holds only the `irondome_cli` modules and metadata. A scan of both archives found no keys, tokens, private keys, home paths or personal email addresses |
| Clean install | The wheel installs into a fresh virtualenv; `--version`, `--help` and `doctor --offline` work |
| Security checklist | Passes; see [SECURITY.md](SECURITY.md) |

## Blocking the release

1. **Maintainer approval (#47)** for the production release.
2. **PyPI project and Trusted Publishing** set up under the publisher's PyPI account (TestPyPI first).

## Resolved

- **SDK dependency removed.** `irondome-sdk` was not on PyPI and PyPI rejects git-pinned
  dependencies, so the CLI calls `POST /v1/check` and `GET /healthz` directly
  (`check_client.py`). `release_check.py --release` now passes.
- **LICENSE added.** MIT, copyright IronDome.

- **Backend deployed.** Device login and Bearer tokens are live on `app.irondome.dev`.
- **Live run (2026-12-09).** Login, whoami, account, usage, keys create/list/revoke, logout, the old
  token's rejection, two live `check` calls (disposable and ordinary address) and an online `doctor`
  all behaved as documented on production. It found one bug (a bad key mapped to the wrong exit code),
  fixed in the same release.

## Release steps

1. Merge the stacked PRs in order; set the version in `pyproject.toml` and move the changelog entries.
2. Rebuild and rerun `python scripts/release_check.py --release`.
3. Publish to TestPyPI; install from it in a clean environment; check the README renders and the
   `irondome-cli` entry point works.
4. **Maintainer approval for production release.** Passing CI does not authorize publication.
5. Publish to PyPI (prefer Trusted Publishing through GitHub Actions), tag the commit, write release notes.
