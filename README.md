# IronDome CLI

Project specification and technical documentation for the official IronDome command-line interface.

**Status:** Design and implementation planning. No PyPI release is included.

## Goal

Create a Python CLI that gives developers terminal access to IronDome capabilities, including email checks and, where supported by the backend, account and API-key workflows.

## Initial decisions

- Language: Python
- Distribution: PyPI
- Package: irondome-cli (import package: irondome_cli; command: irondome-cli). See [ADR 0001](docs/adr/0001-package-and-command-name.md).
- CLI framework: Typer
- Terminal output: Rich
- HTTP client: httpx, where the official SDK does not cover the use case
- Tests: pytest
- Package layout: src/
- Email-check integration: reuse the official IronDome Python SDK where practical

## Documentation

- [Project specification](docs/PROJECT_SPEC.md)
- [Technical decisions](docs/TECHNICAL_DECISIONS.md)
- [Command design](docs/CLI_COMMANDS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Security requirements](docs/SECURITY.md)
- [API and SDK audit](docs/API_INTEGRATION.md)
- [PyPI distribution](docs/PYPI_DISTRIBUTION.md)
- [Roadmap](docs/ROADMAP.md)
- [Milestones](docs/MILESTONES.md)
- [Scripts and CI](docs/AUTOMATION.md)

## Credentials

- Email checks: `IRONDOME_API_KEY`, or `check --key-stdin`.
- Account commands (`login`, `logout`, `whoami`, `account`, `usage`, `keys`) are pending the backend device-login change being merged and deployed; they will not work against the live service yet. `irondome-cli login` (keyring by default, `--store file` as an opt-in fallback), or `IRONDOME_ACCOUNT_TOKEN` with `IRONDOME_APP_URL` for CI. `irondome-cli logout` deletes the stored token.

## Important boundaries

1. Do not assume browser-session authentication is suitable for a CLI.
2. Account authentication and email-check API credentials are separate credential types.
3. Verify backend routes and SDK behavior before implementation.
4. Do not invent endpoints, auth flows, scopes, or response schemas.
5. Do not publish or modify production services without explicit approval.

## Official repository

The official CLI repository is [IrondomeDev/irondome_cli](https://github.com/IrondomeDev/irondome_cli).
