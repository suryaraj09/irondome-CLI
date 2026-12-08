# IronDome CLI Roadmap

This is a proposed sequence, not a delivery commitment.

## Phase 0: Repository and API audit

- [ ] Inspect current CLI repository.
- [ ] Inspect IronDome application/backend.
- [ ] Inspect official SDKs, especially Python.
- [ ] Inspect GATES integration patterns.
- [ ] Verify routes, auth middleware, schemas, and tests.
- [ ] Complete capability matrix in API_INTEGRATION.md.
- [ ] Identify backend and SDK changes.
- [ ] Confirm package naming and maintainer ownership.

**Exit condition:** No MVP command depends on an assumed endpoint or undocumented auth behavior.

## Phase 1: Product and architecture approval

- [ ] Agree on MVP command scope.
- [ ] Confirm supported Python versions.
- [ ] Confirm package and executable names.
- [ ] Agree on account auth flow with backend owners.
- [ ] Confirm API-key lifecycle and permissions.
- [ ] Approve architecture and security model.
- [ ] Decide repository ownership and contribution workflow.

**Exit condition:** Product and backend contracts are approved.

## Phase 2: Package foundation

- [ ] Add package metadata and src/ layout.
- [ ] Add Typer application and help/version output.
- [ ] Add Rich presentation helpers.
- [ ] Add configuration and credential abstractions.
- [ ] Define error mapping and exit codes.
- [ ] Add pytest and CI.

## Phase 3: Core email-check workflow

- [ ] Integrate official Python SDK.
- [ ] Implement initial check command.
- [ ] Add JSON output.
- [ ] Add input validation and useful errors.
- [ ] Test missing credentials, invalid input, API failures, and timeouts.

## Phase 4: Account workflows

Proceed only after backend support is confirmed.

- [ ] Implement approved CLI login flow.
- [ ] Implement logout and whoami.
- [ ] Implement account and usage commands.
- [ ] Implement API-key list/create/revoke.
- [ ] Add destructive-action confirmations.
- [ ] Test expiry, permissions, ambiguous mutation failures, and revocation behavior.

## Phase 5: Developer experience

- [ ] Implement doctor.
- [ ] Decide whether init belongs in MVP.
- [ ] Add selected SDK setup guidance.
- [ ] Add examples and automation documentation.
- [ ] Review generated files and overwrite protections.

## Phase 6: Release readiness

- [ ] Cross-platform test matrix passes.
- [ ] Security checklist passes.
- [ ] Build wheel and source distribution.
- [ ] Validate clean-environment installation.
- [ ] Validate on TestPyPI.
- [ ] Confirm package name and maintainer approvals.
- [ ] Obtain explicit production release approval.
- [ ] Publish and tag release.

## MVP recommendation

Start with the smallest useful, verifiable product:
1. irondome check <email>, powered by the official Python SDK.
2. Clear credential configuration.
3. JSON output and stable exit behavior.
4. doctor for troubleshooting.

Treat account login, usage, and API-key management as a separate milestone until the backend provides an approved CLI authentication flow and stable API contracts.
