# Security Requirements

Security applies to design, implementation, tests, diagnostics, and release.

## Credential separation

### Account authentication

Used for account-level operations such as account details, usage, and API-key management. It must use a backend-supported CLI authentication flow.

Do not:
- Copy browser cookies or dashboard session data.
- Treat an email-check API key as account login.
- Invent a token format or authentication endpoint.
- Trust a client-supplied account identifier as proof of ownership.

### Email-check API key

Used for email-check API/SDK operations. Support environment variables for automation and evaluate OS keyring storage for interactive use. Never echo the full key or include it in logs, errors, telemetry, or diagnostics.

## Storage

- Prefer OS secure credential storage for persistent interactive credentials.
- Support environment variables for CI and ephemeral use.
- Do not store secrets in plaintext configuration by default.
- Document credential removal.
- The login link is shown or opened only if it has the configured app's scheme, host and port (otherwise the CLI prints `<app>/device` and opens nothing); the server's poll interval (max 60 s), approval window (max 15 min) and token lifetime (max 90 days) are clamped, and non-finite values ignored. Crash tracebacks never show local variables.
- The opt-in token file is written to a fresh randomly named file (mode 0600, created exclusively) and renamed into place, in a 0700 folder. On Windows the mode bits do nothing: protection there relies on the user profile's folder permissions, which is one more reason the file store is opt-in.
- Apply restrictive permissions to local files where applicable.

## Transport

- Require HTTPS for production endpoints.
- Keep TLS verification enabled.
- Set connect and overall request timeouts.
- Bound response sizes where practical.
- Validate unexpected redirects, especially when credentials are attached.
- Do not leak authorization headers across hosts.

## Logging and diagnostics

- Redact tokens, API keys, authorization headers, cookies, and secret query parameters.
- Avoid logging full email addresses unless essential.
- Ensure verbose mode does not disable redaction.
- Make doctor output safe to share.

## API-key lifecycle

- Keys must be generated and signed server-side.
- Show a newly created full key only if the backend returns it, and only once.
- Do not persist a full key unless the user explicitly chooses an approved secure store.
- Confirm revocation and identify the exact target.
- Explain propagation delays if revocation is asynchronous.
- Never blindly retry key creation after an ambiguous network failure.

## Authorization

- Backend derives account identity and permissions from authenticated server-side context.
- Never trust a user-supplied account or organization ID for authorization.
- Verify endpoint-specific authorization and request protections during API audit.
- Keep signing material and server secrets exclusively on the server.

## Local execution

- Do not execute generated scripts automatically.
- Do not overwrite user files without confirmation.
- Keep generated configuration minimal and secret-free.
- Avoid shelling out with untrusted input.

## Supply chain and release

- Review dependency changes.
- Build from reviewed, tagged source.
- Protect release credentials.
- Prefer PyPI Trusted Publishing where supported.
- Require explicit maintainer approval for production publication.

## Review checklist

Reviewed 2026-12-08 against the code; evidence in brackets.

- [x] Account and API-key credentials are separate. [different env vars, stores and commands]
- [x] No browser-cookie reuse. [no cookie handling in the source; token-based login only]
- [x] Secrets redacted in all output paths. [`Secret` and `redact()` with registered secrets; tests]
- [x] HTTPS and TLS verification enforced. [app URL must be https or localhost; verification is never disabled]
- [x] Timeouts and bounded responses configured. [15s per-read and 5s connect timeout, 30s total checked between body chunks, 64 KB response cap, redirects not followed]
- [x] Mutation retry behavior reviewed. [no automatic retries; `keys create` is one attempt and reports unknown outcomes]
- [x] Destructive actions require confirmation. [`keys revoke` prompts, `--yes`, refuses without a TTY]
- [x] No secrets in tests, fixtures, examples, or CI logs. [scan of tests and source found no key-shaped values; CI uses no secrets]
- [x] Diagnostics safe to share. [`doctor` output has no keys, emails, usernames or paths]
- [x] Credential deletion documented. [`logout` removes the stored token; README]
