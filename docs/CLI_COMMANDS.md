# Proposed CLI Command Design

This document describes a candidate user experience. It does not assert that all underlying backend operations exist.

## Authentication

    irondome-cli login
    irondome-cli logout
    irondome-cli whoami

Authenticate using a backend-supported CLI flow, remove locally stored credentials, and show the authenticated account without exposing tokens.

**Dependency:** Backend owners must approve and support a CLI authentication flow. Do not reuse copied browser cookies.

## Account and usage

    irondome-cli account
    irondome-cli usage

Show account information and usage/quota details where supported.

**Dependency:** Verify endpoint availability, schema, authorization, and plan semantics.

## API keys

    irondome-cli keys list
    irondome-cli keys create
    irondome-cli keys revoke <key-id>

Show metadata, not existing secret values. If the backend returns a new key secret, display it only once. Confirm revocation and explain any propagation delay.

**Dependency:** Verify key lifecycle endpoints and auth requirements. Never generate or sign server-owned keys locally.

## Email check

    irondome-cli check <email>
    irondome-cli check <email> --json

Use the official IronDome Python SDK wherever possible. Provide concise human output and stable JSON output.

**Dependency:** Audit SDK initialization, input requirements, response fields, and error handling before fixing the command contract.

## Project setup

    irondome-cli init

Potentially detect project type and generate minimal, reviewable configuration or setup guidance. Never overwrite existing files without explicit confirmation. Scope this after reviewing SDK and GATES patterns.

## SDK helpers

    irondome-cli sdk list
    irondome-cli sdk setup python

Potentially list supported SDKs and provide Python setup guidance. Avoid duplicating existing SDK functionality.

## Diagnostics

    irondome-cli doctor

Potential checks: CLI version, Python runtime, configuration discovery, credential presence without values, API reachability, SDK import/version, and remediation hints. Output must be safe to share.

## Global options

Candidate options: --json, --no-color, --verbose, --version, and --help. Verbose mode must never disable secret redaction.

## Exit codes

Define stable categories for success, invalid input, missing credentials, authentication/authorization failure, API/network failure, rate limiting, and unexpected errors. Numeric values should be fixed only when implemented and tested.
