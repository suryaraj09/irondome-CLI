# API and SDK Integration Audit

**Purpose:** Establish verified integration contracts before implementation.

This document distinguishes historical leads from verified facts. Re-check current source, tests, and documentation. Do not implement against assumptions.

## Repositories to inspect

| Repository | Audit focus |
|---|---|
| YogeshPandar/irondome-app | Backend routes, auth middleware, account and key lifecycle |
| IrondomeDev/sdks | Official SDKs, especially Python |
| IrondomeDev/GATES | Supported integration patterns and setup requirements |
| IrondomeDev/irondome_cli | Intended official CLI repository and current contents |

## Historical leads to re-verify

Prior exploration suggested the app may have routes for current user/account information, configuration or overview, usage, billing, settings, and API-key listing/creation/deletion.

Possible route names previously noted include /api/me, /api/config, /api/overview, /api/usage, /api/billing, /api/settings, and /api/keys.

**These are unverified leads, not an API contract.** Confirm current route definitions, methods, middleware, schemas, and tests before using any of them.

Prior notes also suggested account endpoints may depend on a verified browser session and that API-key secrets may be returned only once. Re-check the current implementation. A browser session does not automatically provide a supported CLI authentication flow.

## Capability matrix to complete

Audited 2026-12-08 (Phase 0). Evidence paths are relative to the named repo.

| Capability | Evidence | Status |
|---|---|---|
| Email check | SDK `Client.check(email, *, timeout) -> CheckResult`; also `check_bulk` (max 100) | **Verified existing** (SDK 0.2.0, not yet on PyPI) |
| SDK authentication | `Client(api_key)`; Bearer `dome_acct_v1.` key (`client.py:282-284`); SDK reads no env vars | **Verified existing**; CLI must define its own env var |
| CLI account login | No OAuth/PKCE, device flow, or personal access token. The dashboard supports browser session sign-in only | **Backend change required** |
| Current account | `GET /api/me`: browser session only | **Exists but unsuitable for CLI** |
| Usage | `GET /api/usage?period=`: browser session only. Docs also list `/v1/usage` (outside audited repos) | **Exists but unsuitable for CLI**; `/v1/usage` Unknown |
| List API keys | `GET /api/keys`: browser session only | **Exists but unsuitable for CLI** |
| Create API key | `POST /api/keys`: browser session only and recently authenticated; key shown once | **Exists but unsuitable for CLI** |
| Revoke API key | `DELETE /api/keys/:id` returns 202 `revocation_pending`; revocation propagates asynchronously | **Exists but unsuitable for CLI** |
| Rate limits | `/api/*`: plain 429 with no `Retry-After`. `/v1/*`: 429 `monthly_quota_exceeded`, 503 + `Retry-After` (`APIError.retry_after_seconds`). Per-second `/v1` limits unknown | **Partially verified**; no `X-RateLimit-*` headers anywhere |
| GATES setup | Node-only library, manual setup, no generator (`GATES/README.md`, `docs/public/gates/*`) | **Not in MVP**; narrow helper possible in M6 |

Use statuses such as Verified existing, Exists but unsuitable for CLI, Backend change required, SDK change required, CLI work required, Not in MVP, or Unknown.

## Phase 0 findings (2026-12-08)

### Verified
- All historical route leads exist in the (private) IronDome app repo: `/api/me`, `/api/config`, `/api/overview` (only with `?dashboard=1`), `/api/usage`, `/api/billing`, `/api/settings`, `/api/keys`.
- Every account route is **dashboard-internal**: browser session only, with browser-specific request checks, unversioned, and no public stability statement. Key create and revoke additionally need a recently authenticated session.
- Email-check API keys (`dome_acct_v1.<payload>.<sig>`, Ed25519-signed server-side) work only against `POST https://api.irondome.dev/v1/check` and `/v1/check/bulk`. They cannot call `/api/*`.
- Key lifecycle is server-side: the full key is returned once; revocation is asynchronous.
- The `/v1/*` handler is outside the audited repos, so its implementation and per-second limits are Unknown.

### Python SDK (`IrondomeDev/sdks`, package `irondome-sdk` 0.2.0)
- Import path `irondome`; Python >= 3.11; only dependency `httpx[http2]`. Matches the plan's 3.11+.
- **Not on PyPI** ("pending account review"). Documented install is a git URL pinned to the `javascript/v0.2.0` tag, because no `python/v*` tag exists.
- No retries by design (a retry may bill again). 429 is not a dedicated exception: inspect `APIError.code` and `retry_after_seconds`. Sync timeout is a soft deadline. Its `TimeoutError` shadows the builtin.
- Free tier: 500 checks per organization per month.

### Package identity
- **`irondome` on PyPI is taken** by an unrelated secrets-vault product (author "King Hippopotamus", v4.0.0). Both a name-collision and an impersonation risk. `irondome-cli` is unclaimed.
- Official repo `IrondomeDev/irondome_cli` exists and is **empty** (no commits).

### GATES
- TypeScript/Node library with no Python surface. The CLI must not duplicate its screening client, canonicalization, connectors, or Postgres logic. Convention worth copying: API key from env var or stdin, never a command-line argument.

### Required backend changes (for M5)
1. A CLI-grade auth grant: device authorization or loopback OAuth with PKCE issuing scoped, short-lived, revocable tokens (or a personal-access-token model).
2. A non-browser Bearer path for account routes, since today's mutations require browser Origin and header checks.
3. A step-up replacement for the one-hour session-freshness rule on key create/revoke.
4. A versioned public API with a documented schema, and `Retry-After` / `X-RateLimit-*` headers on 429.
5. Token revocation list and audit log.
6. Possibly a CLI-usable usage endpoint (`/v1/usage` is documented but unaudited).

### SDK gaps
- No env var or config support (CLI defines its own).
- Not published to PyPI.
- No account, usage, or key-management APIs.

### Recommended MVP command set
`irondome-cli check <email>` (+ `--json`, bulk later), `doctor`, API key via env var or stdin. Treat `login`, `account`, `usage`, `keys` as M5, blocked on backend change 1 and 2. Keep `init` / `sdk setup` out of the MVP; if built, limit to a docs checklist, a placeholder-only `.env.example`, and a key-presence check.

### Questions requiring approval
- Final package name (`irondome-cli`?) and command name, given the `irondome` collision.
- Whether the CLI depends on a git-pinned SDK or waits for the PyPI release.
- Whether this plan moves into `IrondomeDev/irondome_cli`.
- Whether the backend owners will build a CLI auth flow.

## Endpoint audit template

For each endpoint, record:
- HTTP method and exact path.
- Source file and relevant tests.
- Authentication mechanism and scopes.
- Request schema and validation.
- Response schema.
- Error responses and status codes.
- Rate limits and retry guidance.
- Whether it is public/stable or dashboard-internal.
- Whether a CLI-compatible flow exists.
- Open questions and backend owner.

## Python SDK audit

Confirm install name, import path, supported Python versions, client initialization, credential configuration, email-check method, response types, timeout/retry behavior, exception hierarchy, async support, and versioning policy.

The CLI should delegate email-check domain behavior to the official SDK where it meets requirements.

## Authentication investigation

Ask backend owners whether they intend to support OAuth authorization code with PKCE, device authorization, or another explicitly approved CLI flow.

Document token audience, scopes, expiry, refresh, revocation, storage, and logout semantics. Do not infer support from the dashboard session mechanism.

## Required audit output

1. Completed capability matrix with source evidence.
2. Exact verified API contracts.
3. Required backend changes.
4. SDK gaps.
5. Recommended MVP command set.
6. Security and ownership questions requiring approval.
