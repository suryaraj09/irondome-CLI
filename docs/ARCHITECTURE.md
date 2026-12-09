# Proposed Architecture

**Status:** Conceptual. Finalize after auditing the SDK and backend.

## Principles

1. Separate command parsing and presentation from API/SDK operations.
2. Call the IronDome HTTP API through a small built-in client (the SDK is not a dependency; see TECHNICAL_DECISIONS).
3. Isolate account authentication from email-check credentials.
4. Centralize configuration, output, error mapping, and diagnostics.
5. Keep network operations bounded and testable.
6. Avoid undocumented dependencies on dashboard internals.

## Conceptual layers

    User / Shell
        |
        v
    Typer command layer
        |
        +--> Output and exit-code layer
        +--> Configuration and credential providers
        |
        v
    Use-case / services layer
        |
        +--> Official IronDome Python SDK (email checks)
        +--> Reviewed account API client (only if supported)

## Candidate package structure

    src/
      irondome_cli/
        __init__.py
        main.py
        cli.py
        config.py
        output.py
        exceptions.py
        auth/
          flow.py
          credentials.py
        commands/
          account.py
          auth.py
          check.py
          doctor.py
          init.py
          keys.py
          sdk.py
          usage.py
        services/
          email_checks.py
          account.py
        api/
          client.py
          models.py
    tests/
      unit/
      integration/

This is illustrative. Remove abstractions that duplicate the official SDK.

## Credential providers

Use narrow interfaces for account credentials and email-check API credentials. The rest of the CLI should not need to know whether credentials came from environment variables, OS keyring, or another approved provider.

## API client

Add a dedicated account API client only if no official client covers the use case. Centralize base URL, HTTPS enforcement, timeouts, response validation, error translation, and safe retry policy.

Never blindly retry a non-idempotent mutation.

## Error handling

Map SDK/API failures to stable CLI-level errors. Preserve useful context while redacting credentials and avoiding raw response dumps that may contain personal data.

## Testing seams

Inject or mock the SDK client, account API transport, credential providers, configuration, and terminal output. Tests must not require production credentials or call production services.
