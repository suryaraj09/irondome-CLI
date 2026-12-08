# Package and command name: irondome-cli

Status: accepted (2026-12-08)

The name `irondome` on PyPI belongs to an unrelated secrets-vault product, which also installs a command named `irondome` and a Python package named `irondome`. The official IronDome Python SDK likewise imports as `irondome`, so installing the vault package and the SDK in one environment would overwrite each other. This CLI therefore uses `irondome-cli` for the PyPI distribution and the command, and `irondome_cli` for the import package, so it never shares a name with either.

## Consequences

- Examples in `CLI_COMMANDS.md` use `irondome-cli`. A shorter alias can be added later if the maintainers want one.
- `irondome-cli` is unclaimed on PyPI. It is not to be uploaded, even as a placeholder, without explicit release approval.
