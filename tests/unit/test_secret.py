from irondome_cli.secret import Secret, mask_emails, redact


def test_secret_never_shows_value_in_repr_or_str():
    s = Secret("dome_acct_v1.payload.sig")
    assert "payload" not in repr(s)
    assert "payload" not in str(s)
    assert f"{s}" == "****"


def test_reveal_returns_the_value():
    assert Secret("abc").reveal() == "abc"


def test_redact_masks_registered_secrets():
    s = Secret("hunter2hunter2")
    assert redact("key is hunter2hunter2!", [s]) == "key is ****!"


def test_redact_masks_irondome_key_patterns_without_registration():
    text = "failed with dome_acct_v1.abcDEF123.sigSIG456 today"
    assert "abcDEF123" not in redact(text)
    assert redact(text).count("****") == 1


def test_redact_leaves_plain_text_alone():
    assert redact("nothing secret here") == "nothing secret here"


def test_mask_emails_hides_addresses_but_keeps_other_text():
    assert mask_emails("could not check alice@example.com today") == "could not check **** today"
    assert mask_emails("no address here") == "no address here"


def test_mask_emails_handles_several_addresses():
    assert mask_emails("a@b.co and c.d+e@f.org") == "**** and ****"


def test_key_pattern_stops_at_json_delimiters():
    from irondome_cli.secret import MASK, redact

    assert redact('{"a": "dome_acct_v1.x.y", "b": 1}') == f'{{"a": "{MASK}", "b": 1}}'


def test_clean_strips_terminal_control_characters_but_keeps_text():
    from irondome_cli.secret import clean

    hostile = "ok\x1b[2J\x1b]0;title\x07 line\r\nnext\tcol\x7f\x9b31m"
    assert clean(hostile) == "ok[2J]0;title line\nnext\tcol31m"
    assert "\x1b" not in clean(hostile) and "\r" not in clean(hostile)
