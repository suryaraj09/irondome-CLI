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

| Capability | Evidence required | Status |
|---|---|---|
| Email check | Python SDK method, models, errors | Not audited |
| SDK authentication | Supported API-key configuration | Not audited |
| CLI account login | Supported OAuth/device/token flow | Not audited |
| Current account | Route, auth, response schema | Not audited |
| Usage | Route, auth, quota semantics | Not audited |
| List API keys | Route, permissions, returned metadata | Not audited |
| Create API key | Route, validation, one-time secret behavior | Not audited |
| Revoke API key | Route, authorization, propagation | Not audited |
| Rate limits | Headers, errors, retry guidance | Not audited |
| GATES setup | Supported frameworks and scaffolding | Not audited |

Use statuses such as Verified existing, Exists but unsuitable for CLI, Backend change required, SDK change required, CLI work required, Not in MVP, or Unknown.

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
