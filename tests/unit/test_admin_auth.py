"""The admin session: a signed, expiring token that only the admin password can make."""

from arzi.web.admin_auth import make_token, password_matches, token_is_valid

NOW = 1_800_000_000.0
PASSWORD = "correct horse battery staple"


def test_a_fresh_token_is_valid() -> None:
    assert token_is_valid(make_token(PASSWORD, NOW), PASSWORD, NOW + 60)


def test_a_token_expires() -> None:
    token = make_token(PASSWORD, NOW, ttl_s=3600)
    assert not token_is_valid(token, PASSWORD, NOW + 3601)


def test_a_token_from_another_password_is_refused() -> None:
    assert not token_is_valid(make_token("something else", NOW), PASSWORD, NOW)


def test_a_tampered_or_malformed_token_is_refused() -> None:
    expiry, signature = make_token(PASSWORD, NOW).split(".")
    assert not token_is_valid(f"{int(expiry) + 999}.{signature}", PASSWORD, NOW)
    for bad in ("", "abc", "1.2.3", ".", "x.y"):
        assert not token_is_valid(bad, PASSWORD, NOW)


def test_password_check() -> None:
    assert password_matches(PASSWORD, PASSWORD)
    assert not password_matches("wrong", PASSWORD)
    assert not password_matches("", PASSWORD)
