# Request: CLI-compatible login for the IronDome backend

**To:** backend owner 
**From:** IronDome CLI project
**Status:** Draft. Not sent. A reference implementation of this proposal is prepared and tested locally; it is to be offered to the backend owner as a draft pull request.

## What we want

`irondome-cli login` should open the user's browser, let them sign in as they do on the dashboard, and hand the CLI a token it can use for account commands (`whoami`, `account`, `usage`, `keys list|create|revoke`).

## Why the current backend can't do this

From the Phase 0 audit of the app backend:

- Account routes accept only a browser session cookie, and no raw session-token endpoint exists.
- Changes require browser-specific request checks that a CLI cannot supply legitimately.
- Key create and revoke require a recently authenticated session.
- No bearer-token, device-authorization, or personal-access-token mechanism is enabled for account routes.
- Email-check keys (`dome_acct_v1.`) are scoped to `/v1/check` and are rejected by `/api/*`.

The only way to script the account routes today is to copy a browser cookie and fake the headers. We will not build that.

## Proposed flow

**Device authorization (RFC 8628).** The CLI requests a code, shows it, and opens the user's browser to an approval page behind the existing sign-in. The user confirms the code matches their terminal and approves; the CLI, which has been polling, receives a token. This works on headless machines and over SSH, and the browser opens automatically when there is one.

A loopback redirect with PKCE would also work, but the device flow needs less custom security code and the auth library already provides it.

## What the backend needs

1. An authorize page and the token exchange (or device endpoints).
2. Tokens that are scoped, short-lived, refreshable, and individually revocable, with a list of active CLI sessions in the dashboard.
3. A Bearer-token path for account routes alongside the cookie path, without the browser-specific request checks for token callers.
4. A step-up rule for key create and revoke that works with tokens, replacing the one-hour session-freshness check.
5. A versioned, documented schema for the routes the CLI will call, plus `Retry-After` and `X-RateLimit-*` headers on 429.
6. An audit log entry for token issue, use, and revoke.

## Smaller alternative

A personal access token: the user creates it in the dashboard and pastes it into `irondome-cli login --token-stdin`. This is less polished but needs only items 2 (long-lived, scoped, revocable), 3 and 4 above.

## Questions for the backend owner

- Is a CLI login flow wanted at all, and which option: loopback, device, or personal access token?
- What token lifetime, refresh, and scope model fits the existing key policy?
- Should CLI tokens be allowed to create and revoke keys, or only read account data and usage?
- Is `/v1/usage` (documented, handler outside the app repo) usable with an email-check key? If so, `usage` may not need account auth.

## What the CLI will do meanwhile

Ship v0.1 with `check` and `doctor`, which need only an email-check API key. Account commands stay out of scope until this is resolved (M5).
