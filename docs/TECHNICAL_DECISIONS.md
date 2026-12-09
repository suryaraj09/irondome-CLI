# Technical Decisions

**Status:** Initial decisions and proposals. Revisit after repository and API audits.

## User-selected direction

| Decision | Direction |
|---|---|
| Implementation language | Python |
| Distribution | PyPI |

## Initial engineering proposals

| Area | Proposal | Notes |
|---|---|---|
| Package name | irondome-cli | Decided in M1; `irondome` is taken on PyPI (ADR 0001) |
| Executable | irondome-cli | Decided in M1; `irondome` is installed by an unrelated vault product (ADR 0001) |
| CLI framework | Typer | Type-hinted command interface |
| Terminal formatting | Rich | Tables and readable status output |
| HTTP client | httpx | Only where SDK does not cover the need |
| Tests | pytest | Unit and integration tests |
| Package layout | src/ | Standard package isolation |
| Python minimum | 3.11+ | Confirm against SDK and dependency support |
| CI | GitHub Actions | Lint, test, build |
| Release | TestPyPI then PyPI | Production release requires approval |

## Dependency policy

- Keep runtime dependencies small.
- Prefer the official IronDome Python SDK for email-check operations.
- Avoid duplicating SDK behavior.
- keyring and httpx are mandatory runtime dependencies as of M5 (account token storage and the account API client). Where no system keyring exists, `login --store file` is the explicit fallback.
- Use maintained dependencies and document compatibility.

## Configuration precedence proposal

For non-secret settings:
1. Explicit command-line option
2. Environment variable
3. User configuration file
4. Built-in default

For secrets, do not silently fall back to plaintext config files. Prefer explicit environment variables or OS credential storage.

## Output contract

- Human-readable output by default.
- Consistent JSON mode for automation.
- Redact secrets in every output mode.
- Use stderr for errors and stdout for successful command data where practical.
- Define and test stable exit codes before release.

## Decisions made in M1 (2026-12-08)

| Decision | Outcome |
|---|---|
| Package / command | `irondome-cli` for both; import package `irondome_cli`. See [ADR 0001](adr/0001-package-and-command-name.md) |
| Repository | Develop in `suryaraj09/irondome-CLI` for now. The official `IrondomeDev/irondome_cli` repo will replace it later |
| SDK dependency | Develop against the Python SDK pinned by git commit. The CLI's PyPI release waits until the SDK is published on PyPI, because PyPI rejects direct-URL dependencies (gate in M7) |
| Python minimum | 3.11+, matching the SDK |
| Account login | Browser-based login (`irondome-cli login` opens the browser). It needs backend support, so M5 is blocked and out of v0.1. The request to the backend owner is drafted in [BACKEND_REQUEST_CLI_AUTH.md](BACKEND_REQUEST_CLI_AUTH.md) and not yet sent |
| v0.1 scope | `check`, `doctor`, key from `IRONDOME_API_KEY` or stdin (never an argument), `--json`, stable exit codes. Bulk, keyring, `init`/`sdk setup`, and account commands come later |

## Decisions made in M3

| Decision | Outcome |
|---|---|
| Disposable result | A successful check exits 0 even when the address is disposable. Scripts read `disposable` in the `--json` output |
| Key input | `IRONDOME_API_KEY` or `--key-stdin`. Never a command-line argument |
| Errors | Messages are fixed strings. They never contain the key, a raw response, or the address being checked. Registered secrets and email addresses are masked on every error path |
| SDK client | One client per check, always closed. The SDK is pinned by git commit, so the CLI cannot be released to PyPI until the SDK is published (M7 gate) |
| Retries | None. The SDK does not retry, since a retry may bill again |

## Decisions made in M4

| Decision | Outcome |
|---|---|
| Report | `doctor` always prints its report to stdout. Exit code: the highest specific code among failed checks (API 5), independent of check order; a failed python or sdk check exits 1 |
| Credentials | A missing `IRONDOME_API_KEY` is a warning, not a failure: `doctor` has no `--key-stdin`, and a key may legitimately arrive that way when running `check` |
| Shape | Each module reports its own health as a `Check`; `doctor` only aggregates |
| Reachability | Calls the SDK's unauthenticated health endpoint with a placeholder key, so the real key is never sent. `--offline` skips it |
| Safe to share | Reports contain no key, email address, username or path. Credentials are shown only as set / not set |

## Decisions made in M5 (CLI side)

| Decision | Outcome |
|---|---|
| Login | Device flow. The CLI prints a code and opens the browser. The app URL is required (`--app-url` or `IRONDOME_APP_URL`) and must be https, or http://localhost for development. No default is hard-coded |
| Token storage | OS keyring by default. An explicit `--store file` writes a 0600 file. `IRONDOME_ACCOUNT_TOKEN` is a read-only source for CI. Tokens are never printed or logged |
| Token reach | Account token for `me`, usage and key routes only, enforced by the backend |
| `keys create` | One attempt, never retried. On an ambiguous failure it reports that the outcome is unknown and points to `keys list`. The key is printed once and never stored |
| `keys revoke` | Confirmation required, or `--yes`; refuses without a TTY |
| Reauthentication | The backend requires a login under an hour old to create or revoke keys. The CLI reports this and asks the user to log in again |

## Decisions made in M6

| Decision | Outcome |
|---|---|
| `init` | Not in v0.1. The MVP scope approved in M1 excluded it, and a helper that writes files into a project needs overwrite protection and a clear contract first |
| `sdk list` / `sdk setup python` | Not in v0.1. The SDK is not on PyPI yet, so there is nothing stable to generate setup instructions for. The docs describe setup instead |
| Overwrite protection | Not applicable while no command writes project files. Becomes a requirement if `init` is added later |
| Automation docs | [AUTOMATION.md](AUTOMATION.md): credentials, output and exit-code contract, retries and cost, `doctor` in CI, a GitHub Actions example |

## Other decisions (review fixes)

| Decision | Outcome |
|---|---|
| `check` timeout | Default 5 seconds (the SDK client default), overridable with `--timeout` |
| 503 with `Retry-After` | Exit 6 (rate limited) with the retry hint; a 503 without it exits 5 |
| `keys create` / `keys revoke` | A definite HTTP answer (including 503 `key_management_not_configured`) is not ambiguous. Only network errors, timeouts and 5xx without a definite code report "outcome unknown" and point to `keys list` |
| Cancelled revoke | Exits 1 with "Cancelled" (not invalid input) |

## Decisions made with the startup animation

| Decision | Outcome |
|---|---|
| Hand-rolled ANSI instead of Rich | Deliberate: the animation is stdlib-only (no new dependency) and needs per-frame in-place redraw, which Rich's static rendering does not offer. Rich still renders help and usage errors |
| Config file | First use of `config.json` in the user config folder, read by `irondome_cli.config`. Precedence for a setting is flag, environment variable, config file, default. The only setting today is `animation` |
| Where the gate lives | `sunrise.maybe_play`, so the CLI callback only forwards the flags |
| Relative cursor moves, not cursor-home | Redraws in place without clearing the screen or overwriting the user's scrollback |
| No SDK dependency | The CLI talks to `POST /v1/check` and `GET /healthz` itself (`check_client.py`). The SDK was not on PyPI and PyPI rejects git-pinned dependencies, so it blocked publishing. The client keeps the SDK's safety properties: https only, no redirects, no cookies, proxies ignored, 16 KB response cap, strict response validation, no retry of a billable check. Cost: the wire format is now maintained here too; it is small (two endpoints) and covered by tests, but a change to the API must be mirrored. |
| `keys create` prints the key directly | Not through `present()`, which would mask it as key-shaped text. The comment in `account_commands.py` explains it; failures still go through `present()` |

## Decisions still requiring review

- Account authentication flow: the device-flow endpoints are hard-coded pending backend agreement (see [BACKEND_REQUEST_CLI_AUTH.md](BACKEND_REQUEST_CLI_AUTH.md)).
- MVP command scope.
