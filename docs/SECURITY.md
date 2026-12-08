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

- [ ] Account and API-key credentials are separate.
- [ ] No browser-cookie reuse.
- [ ] Secrets redacted in all output paths.
- [ ] HTTPS and TLS verification enforced.
- [ ] Timeouts and bounded responses configured.
- [ ] Mutation retry behavior reviewed.
- [ ] Destructive actions require confirmation.
- [ ] No secrets in tests, fixtures, examples, or CI logs.
- [ ] Diagnostics safe to share.
- [ ] Credential deletion documented.
