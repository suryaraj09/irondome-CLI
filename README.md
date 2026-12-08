# IronDome CLI

Planning and technical documentation for the official IronDome command-line interface.

**Status:** Planning only. No implementation or PyPI release is included here.

## Goal

Create a Python CLI that gives developers terminal access to IronDome capabilities, including email checks and, where supported by the backend, account and API-key workflows.

## Initial decisions

- Language: Python
- Distribution: PyPI
- Proposed package and executable: irondome (verify PyPI availability and maintainer approval)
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

## Important boundaries

1. Do not assume browser-session authentication is suitable for a CLI.
2. Account authentication and email-check API credentials are separate credential types.
3. Verify backend routes and SDK behavior before implementation.
4. Do not invent endpoints, auth flows, scopes, or response schemas.
5. Do not publish or modify production services without explicit approval.

## Intended workflow

This is the planning workspace. Development can happen here or in a separate implementation repository. When ready, the work can be transferred to a fork of the official repository and proposed upstream through a Pull Request.

Official target repository: IrondomeDev/irondome_cli.
