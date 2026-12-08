# Changelog

All notable changes to irondome-cli. Format follows [Keep a Changelog](https://keepachangelog.com/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

First release (0.1.0) is not published yet: it waits for the IronDome Python SDK on PyPI and
explicit maintainer approval. See [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md).

### Added
- `check <email>`: email check through the official SDK, human and `--json` output.
- `doctor`: diagnostics that are safe to share; `--offline` skips the network check.
- Account commands: `login` (device flow), `logout`, `whoami`, `account`, `usage`,
  `keys list|create|revoke`. These need the matching backend change to be deployed.
- Global options `--json`, `--no-color`, `--verbose`, `--no-anim`, `--version`.
- Startup sunrise animation, off by `--no-anim`, `IRONDOME_NO_ANIM=1` or `{"animation": false}` in `config.json`.
- Stable exit codes (0 to 6), documented in `docs/AUTOMATION.md`.
- API keys are read from `IRONDOME_API_KEY` or `--key-stdin`, never from an argument.
