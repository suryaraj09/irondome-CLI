# IronDome CLI

A command-line interface for IronDome's email checks and account and API-key workflows.

## Language

**Email check**:
A request asking IronDome whether an email address is valid and whether it belongs to a disposable provider.
_Avoid_: Screening, validation

**Email-check API key**:
An opaque Bearer credential (`dome_acct_v1.` format) that authorizes email checks only. It cannot call account routes.
_Avoid_: Token, API token, account key

**Account authentication**:
Proof of who a person is, used for account details, usage and API-key management. The CLI obtains it with a browser device-code login (`irondome-cli login`), pending backend agreement on the endpoints; it can also be supplied as `IRONDOME_ACCOUNT_TOKEN`.
_Avoid_: Login (for the concept), session

**Official SDK**:
The IronDome Python SDK (`irondome-sdk`). The CLI does not depend on it: it was not on PyPI, and PyPI rejects git-pinned dependencies, so the CLI calls the HTTP API directly (`check_client.py`).
_Avoid_: Client library, wrapper

**GATES**:
IronDome's separate Node/TypeScript library for blocking disposable and alias sign-ups. Not part of the CLI.
_Avoid_: Gateway

**Startup animation**:
The small sun that rises at the top-left of the output before a command runs, then stays. Interactive colour terminals only; switched off by `--no-anim`, `IRONDOME_NO_ANIM=1` or `{"animation": false}` in `config.json`. Implemented in `sunrise.py`.
_Avoid_: Intro, splash
