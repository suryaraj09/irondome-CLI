# PyPI Distribution Plan

**Status:** Planning only. No package has been published.

## Package identity

Distribution name: irondome-cli  
Import package: irondome_cli  
Console command: irondome-cli

Decided in M1 (see ADR 0001). `irondome` on PyPI belongs to an unrelated product. The name `irondome-cli` is unclaimed and must not be uploaded, even as a placeholder, without explicit release approval.

Before implementation:
- Check PyPI name availability.
- Confirm IronDome maintainers approve the name and branding.
- Check for naming conflicts and impersonation risk.
- Confirm distribution and import package naming.

## Packaging

Use pyproject.toml, a src/ package layout, a maintained build backend, a console-script entry point, explicit dependency and Python-version metadata, a PyPI-ready README, a license, and a changelog.

## Build and validation

Suggested validation sequence:

    python -m pip install --upgrade build
    python -m build
    python -m pip install --force-reinstall dist/*.whl
    irondome-cli --help
    irondome-cli --version

Also validate wheel and source distribution contents, clean-environment installation, absence of secrets/local files, supported Python versions, and console entry point behavior.

## CI

GitHub Actions should run lint/format checks, tests, package builds, supported Python-version jobs, and cross-platform jobs for Windows, macOS, and Linux where practical.

## Release sequence

1. Complete code and security review.
2. Build wheel and source distribution.
3. Publish to TestPyPI.
4. Install from TestPyPI in a clean environment.
5. Verify metadata, README rendering, dependencies, and command entry point.
6. Obtain explicit release approval.
7. Publish to PyPI.
8. Create a Git tag and GitHub release notes.

Prefer PyPI Trusted Publishing through GitHub Actions when supported. Avoid long-lived API tokens where Trusted Publishing is available.

## Versioning

Use semantic versioning and maintain a changelog. Document deprecations and breaking changes.

## Release safety

Do not publish from an unreviewed branch. Passing CI does not itself authorize a production release.
