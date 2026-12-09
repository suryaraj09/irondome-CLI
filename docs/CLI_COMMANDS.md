# Proposed CLI Command Design

This document describes a candidate user experience. It does not assert that all underlying backend operations exist.

## Authentication

**Status:** Pending backend: these commands depend on the backend device-login change being merged and deployed, and will not work against the live service yet. The same applies to `account`, `usage` and `keys` below. `check` and `doctor` are unaffected.

    irondome-cli login
    irondome-cli logout
    irondome-cli whoami

Authenticate using a backend-supported CLI flow, remove locally stored credentials, and show the authenticated account without exposing tokens.

`login` uses a browser device-code flow and needs `--app-url` (or `IRONDOME_APP_URL`). The token is stored in the OS keyring by default; `--store file` writes a 0600 file under the user config directory instead (readable by any process of the same user; use it only where no keyring exists).

`IRONDOME_ACCOUNT_TOKEN` (with `IRONDOME_APP_URL`) supplies a read-only account token for CI and takes precedence over anything stored.

`logout` signs out on the server (best effort) and always deletes the local token from both the keyring and the token file. It cannot unset `IRONDOME_ACCOUNT_TOKEN`; it warns when that is set.

**Dependency:** Backend owners must approve and support a CLI authentication flow. Do not reuse copied browser cookies.

## Account and usage

    irondome-cli account
    irondome-cli usage

Show account information and usage/quota details where supported.

**Dependency:** Verify endpoint availability, schema, authorization, and plan semantics.

## API keys

    irondome-cli keys list
    irondome-cli keys create
    irondome-cli keys revoke <key-id>

Show metadata, not existing secret values. If the backend returns a new key secret, display it only once. Confirm revocation and explain any propagation delay.

**Dependency:** Verify key lifecycle endpoints and auth requirements. Never generate or sign server-owned keys locally.

## Email check

    irondome-cli check <email>
    irondome-cli check <email> --json

Calls the IronDome HTTP API directly through a small built-in client (`check_client.py`). Provide concise human output and stable JSON output.

The key comes from `IRONDOME_API_KEY` or the first line of stdin with `--key-stdin`. `--timeout SECONDS` (default 5; must be > 0) bounds the request.

`--json` writes these keys to stdout: `detector_version`, `disposable`, `email`, `provider`, `reason`, `request_id`, `valid`. Errors go to stderr as `{"error": {"code": NAME, "message": TEXT}}`. A disposable address still exits 0; read `disposable`.

**Dependency:** Audit SDK initialization, input requirements, response fields, and error handling before fixing the command contract.

## Project setup

    irondome-cli init

Potentially detect project type and generate minimal, reviewable configuration or setup guidance. Never overwrite existing files without explicit confirmation. Scope this after reviewing SDK and GATES patterns.

## SDK helpers

    irondome-cli sdk list
    irondome-cli sdk setup python

Potentially list supported SDKs and provide Python setup guidance. Avoid duplicating existing SDK functionality.

## Diagnostics

    irondome-cli doctor

Checks: CLI version, Python runtime, credential presence without values, API reachability, and remediation hints, and whether `config.json` exists and is readable (never its path or contents). Output must be safe to share.

A missing `IRONDOME_API_KEY` is only a warning, because the key may be passed with `check --key-stdin`. Exit code: 0 when nothing failed; otherwise the highest specific code among failed checks (unreachable API: 5), independent of check order; a failed python or sdk check exits 1.

## Global options

Global options, placed before the command:

| Option | Effect |
|---|---|
| `--json` | Machine-readable output (errors too, on stderr) |
| `--no-color` | No colour in help and error output (sets `NO_COLOR` for the run) |
| `--verbose` | Adds a final `irondome-cli: exit NAME (n)` line on stderr. It never disables redaction |
| `--no-anim` | Skip the startup animation |
| `--version`, `--help` | As usual |

### Startup animation

A small sun rises at the top-left of the output before a command runs, then stays above the
command's output. It plays only on an interactive colour terminal of at least 80x24, and never
for `--json` or `--no-color`. Turn it off with any of:

- `--no-anim` (this run only)
- `IRONDOME_NO_ANIM=1` (also `true`, `yes`, `on`)
- `{"animation": false}` in `config.json` in the user config folder (`~/.config/irondome-cli/` on Linux
  and macOS, `%APPDATA%\irondome-cli\` on Windows)

It is also skipped when stdout is not a terminal, `NO_COLOR` is set, `TERM=dumb` or `CI` is set.
A missing or malformed config file leaves it on.

## Exit codes

Define stable categories for success, invalid input, missing credentials, authentication/authorization failure, API/network failure, rate limiting, and unexpected errors. Implemented values: 0 ok, 1 unexpected (also a cancelled revoke), 2 invalid input, 3 missing credentials, 4 authentication failure, 5 API/network failure, 6 rate limited (also 503 with `Retry-After`).
