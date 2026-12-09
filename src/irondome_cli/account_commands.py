"""Account commands: login, logout, whoami, account, usage, keys. Registered on the app.

Seams (patched in tests): make_client, make_store, _sleep, _clock, _open_browser,
_stdin_is_tty. Commands return an Outcome; present() renders it.
"""

import json
import os
import re
import sys
import time
import webbrowser
from collections.abc import Callable
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any

import typer

from irondome_cli.account_client import (
    AccountApi,
    HttpAccountClient,
    UncertainError,
    validate_app_url,
    validate_key_id,
)
from irondome_cli.email_check import CheckError
from irondome_cli.login_flow import run_login
from irondome_cli.outcome import ExitCode, Failure, Outcome, Success
from irondome_cli.output import present
from irondome_cli.secret import Secret, clean, mask_emails, redact
from irondome_cli.token_store import (
    APP_URL_ENV,
    TOKEN_ENV,
    AnyStore,
    FileStore,
    KeyringStore,
    TokenRecord,
    TokenStore,
    resolve_session,
)

_PERIOD = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_sleep: Callable[[float], None] = time.sleep
_clock: Callable[[], float] = time.time
_open_browser: Callable[[str], object] = webbrowser.open


def _stdin_is_tty() -> bool:
    return sys.stdin.isatty()


def make_client(app_url: str, token: Secret | None) -> AccountApi:
    return HttpAccountClient(app_url, token)


class StoreKind(StrEnum):
    KEYRING = "keyring"
    FILE = "file"


def make_store(kind: StoreKind | None) -> TokenStore | AnyStore:
    """kind None: read/delete from every store. A StoreKind: that one (login)."""
    if kind is StoreKind.FILE:
        return FileStore()
    if kind is StoreKind.KEYRING:
        return KeyringStore()
    return AnyStore([KeyringStore(), FileStore()])


def _progress(text: str) -> None:
    print(clean(text), file=sys.stderr)


def _day(value: Any) -> str:
    if isinstance(value, int | float) and not isinstance(value, bool):
        try:
            return datetime.fromtimestamp(value, UTC).strftime("%Y-%m-%d")
        except (OverflowError, OSError, ValueError):  # a server number outside the date range
            return "-"
    return "-" if value is None else str(value)


def _text(value: Any, none: str = "-") -> str:
    return none if value is None else str(value)


def _finish(ctx: typer.Context, outcome: Outcome, secrets: list[Secret]) -> None:
    code = present(
        outcome,
        as_json=ctx.obj["json"],
        stdout=sys.stdout,
        stderr=sys.stderr,
        secrets=secrets,
        verbose=ctx.obj["verbose"],
    )
    raise typer.Exit(code)


def _authed(ctx: typer.Context, work: Callable[[AccountApi], Outcome]) -> None:
    secrets: list[Secret] = []
    try:
        session = resolve_session(os.environ, make_store(None), _clock())
        secrets.append(session.token)
        outcome = work(make_client(session.app_url, session.token))
    except CheckError as error:
        outcome = Failure(error.code, error.message)
    _finish(ctx, outcome, secrets)


def _identity(me: dict[str, Any]) -> dict[str, Any]:
    user = me.get("user") or {}
    account = me.get("account") or {}
    return {
        "email": user.get("email"),
        "name": user.get("name"),
        "email_verified": user.get("email_verified"),
        "account_id": account.get("id"),
        "account_name": account.get("name"),
        "plan": account.get("plan"),
    }


def _identity_text(data: dict[str, Any]) -> str:
    return (
        f"Email:   {_text(data['email'])}\n"
        f"Account: {_text(data['account_name'])}\n"
        f"Plan:    {_text(data['plan'])}"
    )


def _whoami(client: AccountApi) -> Outcome:
    data = _identity(client.me())
    return Success(data, _identity_text(data))


def _account(client: AccountApi) -> Outcome:
    me = client.me()
    data = _identity(me)
    capabilities = me.get("capabilities") or {}
    data["capabilities"] = capabilities
    data["public_origin"] = me.get("public_origin")
    data["api_endpoint"] = me.get("api_endpoint")
    lines = [_identity_text(data), f"API endpoint: {_text(data['api_endpoint'])}", "Capabilities:"]
    lines += [f"  {name}: {value}" for name, value in sorted(capabilities.items())] or ["  none"]
    return Success(data, "\n".join(lines))


def _usage(client: AccountApi, period: str | None) -> Outcome:
    if period is not None and not _PERIOD.match(period):
        raise CheckError(ExitCode.INVALID_INPUT, "--period must look like YYYY-MM.")
    data = client.usage(period)
    human = "\n".join(
        [
            f"Plan:      {_text(data.get('plan'))}",
            f"Period:    {_text(data.get('period'))}",
            f"Used:      {_text(data.get('used'))}",
            f"Limit:     {_text(data.get('limit'), 'unlimited')}",
            f"Remaining: {_text(data.get('remaining'), 'unlimited')}",
            f"Resets:    {_day(data.get('reset_at'))}",
        ]
    )
    return Success(data, human)


def _keys_table(keys: list[dict[str, Any]]) -> str:
    if not keys:
        return "No API keys."
    rows = [("ID", "NAME", "TIER", "PREFIX", "STATUS", "CREATED", "EXPIRES")]
    for key in keys:
        rows.append(
            (
                _text(key.get("id")),
                _text(key.get("name")),
                _text(key.get("tier")),
                _text(key.get("prefix")),
                _text(key.get("status")),
                _day(key.get("created_at")),
                _day(key.get("expires_at")),
            )
        )
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return "\n".join("  ".join(c.ljust(w) for c, w in zip(row, widths, strict=True)).rstrip()
                     for row in rows)


def _keys_list(client: AccountApi) -> Outcome:
    data = client.list_keys()
    keys = data.get("keys")
    return Success(data, _keys_table(keys if isinstance(keys, list) else []))


def _unknown_outcome(what: str, error: UncertainError | None = None) -> Failure:
    """The mutation may or may not have happened: never claim either, point to `keys list`."""
    message = f"It is unknown whether the key was {what}. Run: irondome-cli keys list "
    message += "before trying again."
    code = ExitCode.API_FAILURE
    if error is not None and error.code == ExitCode.RATE_LIMITED:
        code = error.code
        message += f" {error.message}"
    return Failure(code, message)


def _revoke(client: AccountApi, key_id: str) -> Outcome:
    data = client.revoke_key(key_id)
    notice = data.get("propagation_notice")
    note = notice if isinstance(notice, str) else "Revocation is asynchronous and may take time."
    status = _text(data.get("status"))
    return Success(data, f"Key {key_id}: {status}.\n{note}")


def register(app: typer.Typer) -> None:
    keys_app = typer.Typer(help="Manage API keys.", no_args_is_help=True)
    app.add_typer(keys_app, name="keys")

    @app.command()
    def login(
        ctx: typer.Context,
        app_url: Annotated[
            str | None, typer.Option("--app-url", help=f"IronDome app URL (or {APP_URL_ENV}).")
        ] = None,
        no_browser: Annotated[
            bool, typer.Option("--no-browser", help="Do not open a browser.")
        ] = False,
        store: Annotated[
            str, typer.Option("--store", help="Token storage: keyring (default) or file.")
        ] = "keyring",
    ) -> None:
        """Log in through the browser. The token is stored, never printed."""
        try:
            try:
                kind = StoreKind(store)
            except ValueError:
                raise CheckError(
                    ExitCode.INVALID_INPUT, "--store must be keyring or file."
                ) from None
            raw = app_url or os.environ.get(APP_URL_ENV, "")
            if not raw.strip():
                raise CheckError(
                    ExitCode.INVALID_INPUT, f"Pass --app-url or set {APP_URL_ENV}."
                )
            url = validate_app_url(raw)
            target = make_store(kind)
            target.load()  # fail early if the store is unusable
            grant = run_login(
                make_client(url, None),
                app_url=url,
                open_browser=not no_browser,
                say=_progress,
                sleep=_sleep,
                clock=_clock,
                opener=_open_browser,
            )
            target.save(TokenRecord(url, grant.access_token, _clock() + grant.expires_in))
            where = "the token file" if kind is StoreKind.FILE else "the system keyring"
            outcome: Outcome = Success(
                {"logged_in": True, "app_url": url, "store": store},
                f"Logged in to {url}. The token is stored in {where}.",
            )
        except CheckError as error:
            outcome = Failure(error.code, error.message)
        _finish(ctx, outcome, [])

    @app.command()
    def logout(ctx: typer.Context) -> None:
        """Sign out (best effort) and always delete the local token."""
        remote = False
        notes: list[str] = []
        deleted = False
        try:
            store = make_store(None)
            record = store.load()
            if record is not None:
                try:
                    make_client(validate_app_url(record.app_url), record.access_token).sign_out()
                    remote = True
                except CheckError:
                    notes.append("The server could not be told to sign out; the token may stay "
                                 "valid there until it expires.")
            store.delete()
            deleted = record is not None
        except CheckError as error:
            _finish(ctx, Failure(error.code, error.message), [])
        if os.environ.get(TOKEN_ENV, "").strip():
            notes.append(f"{TOKEN_ENV} is set in the environment; unset it to log out fully.")
        head = "Local token deleted." if deleted else "No stored login found."
        if remote:
            head += " Signed out on the server."
        data = {"local_token_deleted": deleted, "signed_out_remotely": remote}
        _finish(ctx, Success(data, "\n".join([head, *notes])), [])

    @app.command()
    def whoami(ctx: typer.Context) -> None:
        """Show who you are logged in as."""
        _authed(ctx, _whoami)

    @app.command()
    def account(ctx: typer.Context) -> None:
        """Show account details and capabilities."""
        _authed(ctx, _account)

    @app.command()
    def usage(
        ctx: typer.Context,
        period: Annotated[
            str | None, typer.Option("--period", help="Month to show, YYYY-MM.")
        ] = None,
    ) -> None:
        """Show email-check usage for the account."""
        _authed(ctx, lambda client: _usage(client, period))

    @keys_app.command("list")
    def keys_list(ctx: typer.Context) -> None:
        """List API keys (never their secret values)."""
        _authed(ctx, _keys_list)

    @keys_app.command("create")
    def keys_create(
        ctx: typer.Context,
        name: Annotated[str, typer.Option("--name", help="A name for the key.")],
        expires_days: Annotated[
            int | None, typer.Option("--expires-days", help="Days until the key expires.")
        ] = None,
    ) -> None:
        """Create an API key. It is shown once and never retried or stored."""
        secrets: list[Secret] = []
        try:
            if not name.strip():
                raise CheckError(ExitCode.INVALID_INPUT, "--name must not be empty.")
            if expires_days is not None and expires_days < 1:
                raise CheckError(ExitCode.INVALID_INPUT, "--expires-days must be at least 1.")
            session = resolve_session(os.environ, make_store(None), _clock())
            secrets.append(session.token)
            client = make_client(session.app_url, session.token)
            data = client.create_key(name.strip(), expires_days)  # exactly one attempt
        except UncertainError as error:
            _finish(ctx, _unknown_outcome("created", error), secrets)
        except CheckError as error:
            _finish(ctx, Failure(error.code, error.message), secrets)
        api_key = data.get("api_key")
        if not isinstance(api_key, str) or not api_key or clean(api_key) != api_key:
            _finish(ctx, _unknown_outcome("created"), secrets)
        # The new key is printed directly: present() would mask it as key-shaped text.
        # Everything else still goes through the redactor.
        if ctx.obj["json"]:
            rest = {**data, "api_key": ""}
            shown = json.loads(redact(mask_emails(json.dumps(rest, sort_keys=True)), secrets))
            shown["api_key"] = api_key
            print(json.dumps(shown, indent=2, sort_keys=True), file=sys.stdout)
        else:
            print(api_key, file=sys.stdout)
        note = (
            f"Created key {data.get('id')} ({data.get('name')}). Store it now: it will not be "
            "shown again."
        )
        print(clean(redact(mask_emails(note), secrets)), file=sys.stderr)
        raise typer.Exit(0)

    @keys_app.command("revoke")
    def keys_revoke(
        ctx: typer.Context,
        key_id: Annotated[str, typer.Argument(help="The 32-character key id.")],
        yes: Annotated[bool, typer.Option("--yes", help="Skip the confirmation.")] = False,
    ) -> None:
        """Revoke an API key. Asks for confirmation unless --yes."""
        secrets: list[Secret] = []
        try:
            validate_key_id(key_id)
            session = resolve_session(os.environ, make_store(None), _clock())
            secrets.append(session.token)
            if not yes:
                if not _stdin_is_tty():
                    raise CheckError(
                        ExitCode.INVALID_INPUT,
                        "Refusing to revoke without confirmation: use --yes.",
                    )
                prompt = f"Revoke API key {key_id}? Clients using it will stop working."
                if not typer.confirm(prompt):
                    raise CheckError(ExitCode.UNEXPECTED, "Cancelled; the key was not revoked.")
            outcome = _revoke(make_client(session.app_url, session.token), key_id)
        except UncertainError as error:
            outcome = _unknown_outcome("revoked", error)
        except CheckError as error:
            outcome = Failure(error.code, error.message)
        _finish(ctx, outcome, secrets)
