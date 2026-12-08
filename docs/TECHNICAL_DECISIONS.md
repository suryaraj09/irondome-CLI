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
| Package name | irondome | Check availability and obtain maintainer approval |
| Executable | irondome | Proposed command name |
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
- Evaluate keyring support on Windows, macOS, and Linux before making it mandatory.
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

## Decisions still requiring review

- Supported Python versions.
- Final package and executable names.
- Account authentication flow.
- Whether keyring is required, optional, or an extra.
- Whether a dedicated account API client is needed.
- MVP command scope.
