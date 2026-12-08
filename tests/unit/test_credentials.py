import io

import pytest

from irondome_cli.credentials import ENV_VAR, MissingCredentialsError, resolve_email_check_key


def test_reads_key_from_environment():
    key = resolve_email_check_key(env={ENV_VAR: "k-from-env"})
    assert key.reveal() == "k-from-env"


def test_stdin_wins_over_environment_when_requested():
    key = resolve_email_check_key(
        env={ENV_VAR: "k-from-env"}, key_stdin=True, stdin=io.StringIO("k-from-stdin\n")
    )
    assert key.reveal() == "k-from-stdin"


def test_missing_key_raises():
    with pytest.raises(MissingCredentialsError):
        resolve_email_check_key(env={})


def test_blank_values_count_as_missing():
    with pytest.raises(MissingCredentialsError):
        resolve_email_check_key(env={ENV_VAR: "   "})
    with pytest.raises(MissingCredentialsError):
        resolve_email_check_key(env={}, key_stdin=True, stdin=io.StringIO("\n"))


def test_error_message_names_the_env_var_but_never_a_key():
    with pytest.raises(MissingCredentialsError) as exc:
        resolve_email_check_key(env={})
    assert ENV_VAR in str(exc.value)
