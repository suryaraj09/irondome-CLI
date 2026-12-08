# IronDome CLI: Project Specification

**Status:** Initial proposal. Implementation has not started.

## 1. Product vision

Build an official developer-facing IronDome CLI distributed through PyPI. It should provide a consistent terminal experience for supported IronDome workflows, safe credential handling, automation-friendly output, and useful diagnostics.

## 2. Goals

- Run IronDome email checks from a terminal.
- Reuse the official Python SDK instead of reimplementing domain logic.
- Provide account, usage, and API-key management if supported by reviewed backend APIs.
- Support interactive use and scripts/CI.
- Provide human-readable output by default and JSON for automation.
- Support Windows, macOS, and Linux.

## 3. Non-goals for the initial release

- Replacing the web dashboard.
- Reimplementing the backend or official SDK.
- Creating an authentication protocol without backend-owner agreement.
- Duplicating GATES runtime integrations.
- Managing billing unless an approved API and product requirement exist.
- Publishing before release approval.

## 4. Initial technology decisions

| Area | Proposal |
|---|---|
| Language | Python |
| Python version | 3.11+ proposed; confirm against SDK |
| Distribution | PyPI |
| Package name | irondome-cli (import package irondome_cli) |
| Executable | irondome-cli |
| CLI framework | Typer |
| Terminal output | Rich |
| HTTP client | httpx, if needed beyond SDK |
| Tests | pytest |
| Packaging | pyproject.toml and src/ layout |
| Credential storage | OS keyring where appropriate; environment variables for automation |
| CI | GitHub Actions |
| Release | TestPyPI, then PyPI |

## 5. Proposed command areas

- Authentication: login, logout, whoami
- Account: account details
- Usage: usage and quota information
- API keys: create, list, revoke
- Email checks: check an email address
- Setup: initialize project configuration
- SDK helpers: list or scaffold supported SDK integrations
- Diagnostics: doctor

These are proposed user experiences, not evidence that corresponding APIs already exist. See CLI_COMMANDS.md.

## 6. Credential model

Account authentication and email-check API keys must be treated separately.

**Account authentication** is for account-level operations such as account details, usage, and API-key management. It requires a supported CLI auth flow from the backend. Do not copy browser cookies or repurpose an email-check API key.

Potential flows to investigate include OAuth authorization code with PKCE or device authorization. Neither is assumed to exist today.

**Email-check API key** is for email-check API/SDK operations. Support environment variables for automation and evaluate secure OS credential storage for interactive use. Never print or log the full key.

## 7. Existing ecosystem to audit

- YogeshPandar/irondome-app: application and backend.
- IrondomeDev/sdks: official SDKs, especially Python.
- IrondomeDev/GATES: integration library and supported setup patterns.
- IrondomeDev/irondome_cli: intended official CLI repository.

Revalidate all prior observations against current source, docs, and tests.

## 8. Architecture principles

- Separate command presentation from API/SDK operations.
- Reuse the official SDK for email-check logic.
- Isolate account authentication behind a credential-provider abstraction.
- Centralize configuration, output formatting, and error mapping.
- Keep network operations bounded and testable.
- Avoid coupling to undocumented dashboard internals.

## 9. Security

- Never commit credentials or signing secrets.
- Redact secrets from logs, errors, and diagnostics.
- Require HTTPS and TLS verification.
- Use timeouts and bounded responses.
- Do not blindly retry non-idempotent mutations.
- Do not locally generate or sign server-owned API keys.
- Confirm destructive actions.
- Derive account ownership and authorization server-side.

See SECURITY.md.

## 10. API and SDK integration

Before implementation, verify routes, authentication, schemas, rate limits, errors, and SDK capabilities from source and tests. Unknowns must remain marked as unknown.

See API_INTEGRATION.md.

## 11. Packaging and release

Use standard Python packaging, build wheel and source distributions, test installation in a clean environment, and validate on TestPyPI before production release.

See PYPI_DISTRIBUTION.md.

## 12. Delivery sequence

1. Audit repositories and create a verified capability matrix.
2. Agree on commands, auth, API contracts, and package identity.
3. Build package foundation and tests.
4. Implement email checks through the official SDK.
5. Implement account and API-key commands only after backend support is confirmed.
6. Add diagnostics and selected setup helpers.
7. Validate cross-platform behavior and release readiness.
8. Publish only after explicit approval.

See ROADMAP.md.

## 13. Open questions

- ~~Is irondome available as a PyPI distribution name?~~ Resolved: no. Using irondome-cli (ADR 0001).
- Which Python versions does the official SDK support?
- What is the current email-check SDK/API contract?
- Does the backend offer a CLI-compatible account-auth flow?
- Which account and API-key endpoints are supported, and what are their auth requirements?
- What rate limits and plan restrictions must be communicated?
- Which commands belong in the MVP?
- Should development remain in this repo or move to the official CLI repo?

## 14. Definition of success

The first release should be easy to install, safe to configure, predictable in scripts, useful for the primary email-check workflow, aligned with supported backend contracts, and covered by automated tests and release documentation.
