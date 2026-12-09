# IronDome CLI Milestones

Delivery milestones derived from [ROADMAP.md](ROADMAP.md). This is a proposed sequence, not a delivery commitment. Each milestone has a verifiable exit condition.

## Overview

| # | Milestone | Release scope |
|---|---|---|
| M0 | Audit and contracts | Pre-work |
| M1 | Approvals | Pre-work |
| M2 | Package foundation | First release |
| M3 | MVP: `irondome-cli check` | First release |
| M4 | Diagnostics | First release |
| M5 | Account workflows | Later (blocked on backend) |
| M6 | Developer experience | Later |
| M7 | Release readiness | Gate for every release |

The first release is M2 + M3 + M4. M5 can slip without blocking it.

## M0: Audit and contracts

Verify what exists before building anything. See [API_INTEGRATION.md](API_INTEGRATION.md).

- [x] Inspect `IrondomeDev/irondome_cli` (current contents)
- [x] Inspect `YogeshPandar/irondome-app` (routes, auth middleware, key lifecycle)
- [x] Inspect `IrondomeDev/sdks`, especially the Python SDK
- [x] Inspect `IrondomeDev/GATES` integration patterns
- [x] Complete the capability matrix with source evidence
- [x] List required backend and SDK changes

**Exit:** No MVP command depends on an assumed endpoint or undocumented auth behavior.

## M1: Approvals

- [x] Agree on MVP command scope
- [x] Confirm supported Python versions against the SDK
- [x] Confirm PyPI name availability and maintainer approval for `irondome-cli`
- [x] Decide repository ownership (this repo vs. `IrondomeDev/irondome_cli`)
- [x] Approve architecture and security model (approved 2026-12-08)

**Exit:** Maintainers have signed off on scope, naming, and contracts.

## M2: Package foundation

- [x] `pyproject.toml` with metadata, Python version, console-script entry point
- [x] `src/irondome_cli/` layout (renamed from `src/irondome/` by ADR 0001)
- [x] Typer app with `--help` and `--version`
- [ ] Rich output helpers and `--json` / `--no-color` / `--verbose` global options
- [ ] Configuration precedence (flag, env var, config file, default)
- [x] Credential provider abstraction (env var first; keyring evaluated)
- [x] Error mapping and stable exit codes
- [x] pytest setup and GitHub Actions CI (lint, test, build)

**Exit:** CI is green and `irondome-cli --help` / `irondome-cli --version` work after a clean install.

_Status: `--json`, `--no-color` and `--verbose` work (see CLI_COMMANDS.md). Still open: Rich output helpers (output is plain text; Rich only renders help and usage errors) and a general configuration-precedence chain (flag, env var, config file, default): `irondome_cli.config` reads `config.json`, but only the `animation` setting uses it today._

## M3: MVP: `irondome-cli check`

- [x] Integrate the official IronDome Python SDK
- [x] `irondome-cli check <email>` with human-readable output
- [x] `--json` output with a stable schema
- [x] Input validation and useful error messages
- [x] Tests: missing credentials, invalid input, API failures, timeouts (SDK mocked)
- [x] Secrets and full email addresses redacted in logs and errors

- [x] Run against the real API with a test key (2026-12-09: a disposable and an ordinary address, both correct)

**Exit:** `check` works end to end against a mocked SDK, and against the real API using a test key supplied by a maintainer.

_Status: done. Tested against a mocked SDK and run against production with a real key created through the CLI. That run found that the live API reports a bad key as `invalid_authorization` (HTTP 401), which the CLI now maps to exit code 4 by status as well as by code._

## M4: Diagnostics

- [x] `irondome-cli doctor`: CLI version, Python runtime, credential presence (never values), API reachability, SDK version
- [x] Config discovery (`doctor` reports whether `config.json` exists and is readable)
- [x] Remediation hints for each failed check
- [x] Output reviewed to confirm it is safe to share

**Exit:** `doctor` output contains no secrets in any mode, including `--verbose`.

_Status: done. Missing credentials is a warning (a key may arrive via `check --key-stdin`), not a failure. The reachability check calls the SDK's unauthenticated health endpoint with a placeholder key, so the real key is never sent. `--offline` skips it. Exit code: the highest specific code among failed checks (API 5); a failed python or sdk check exits 1._

## M5: Account workflows

Blocked until the backend provides an approved CLI auth flow and stable API contracts (M0/M1).

- [ ] Agree on account auth flow with backend owners (direction chosen: browser login via device code; request in BACKEND_REQUEST_CLI_AUTH.md, not yet sent). Moved here from M1.
- [ ] `login`, `logout`, `whoami` (CLI side built; not working against the live service until the backend change is merged)
- [ ] `account` and `usage` (same)
- [ ] `keys list`, `keys create`, `keys revoke <key-id>` (same)
- [x] Confirmation for destructive actions
- [x] One-time display of newly created keys
- [x] No blind retry of key creation after ambiguous failures
- [x] Tests: token expiry, permissions, ambiguous mutation failures, revocation behavior

**Exit:** All account commands pass tests against approved endpoints with no browser-cookie reuse.

_Status: done. Built and tested against a mocked server, then run end to end against production (`app.irondome.dev`, 2026-12-09): login with browser approval, whoami, account, usage, keys create, list and revoke, logout, and rejection of the old token. The backend change is merged and deployed. The one finding was a wrong auth error mapping for `check`, fixed separately. Still open: replies to the questions on the backend PR (token lifetime, key permissions, client id) and the backend issues (#49-#53)._

## M6: Developer experience

- [x] Decide whether `init` is in scope
- [x] Decide whether `sdk list` / `sdk setup python` is in scope
- [x] Examples and CI/automation documentation
- [x] Overwrite protection for any generated files (not applicable: no command writes project files)

**Exit:** Scope decisions recorded in [TECHNICAL_DECISIONS.md](TECHNICAL_DECISIONS.md); any shipped helper is documented and tested.

_Status: `init` and `sdk setup` are deferred past v0.1 (decision recorded; consistent with the MVP scope approved in M1). The automation guide is [AUTOMATION.md](AUTOMATION.md); its examples were checked against the real CLI. Revisit the deferral if users ask for project scaffolding._

## M7: Release readiness

Applies before every release.

- [x] Windows, macOS, Linux test matrix passes
- [x] Security checklist in [SECURITY.md](SECURITY.md) passes
- [x] Build wheel and sdist; verify contents contain no secrets or local files
- [x] Clean-environment install test
- [ ] Publish to TestPyPI and verify install, README rendering, entry point
- [ ] Changelog and license present (changelog done; LICENSE file missing, the maintainers must choose it)
- [ ] **Explicit maintainer approval for production release**
- [ ] Publish to PyPI (prefer Trusted Publishing), tag, and write release notes

**Exit:** Released with maintainer approval. Passing CI alone does not authorize publication.

_Status: prep done locally and recorded in [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md). Nothing is published. The SDK dependency is removed (direct API client) and the MIT LICENSE is added; what remains is the TestPyPI run, maintainer approval and the publish. The backend is deployed and `check` and the account commands have been verified against production._
