"""The per-visitor rate limit used on the session and speech endpoints."""

from arzi.web.ratelimit import RateLimiter


def test_rate_limiter_refuses_after_limit() -> None:
    now = [0.0]
    limiter = RateLimiter(max_events=3, window_s=60, clock=lambda: now[0])
    assert all(limiter.allow("ip") for _ in range(3))
    assert not limiter.allow("ip")
    assert limiter.allow("other-ip")
    now[0] = 61.0
    assert limiter.allow("ip")


def test_a_made_up_address_does_not_dodge_the_limit() -> None:
    from starlette.requests import Request

    from arzi.web.deps import client_ip

    sent = (b"x-forwarded-for", b"1.2.3.4, 203.0.113.9")  # the first is the caller's own invention
    request = Request({"type": "http", "headers": [sent]})
    assert client_ip(request) == "203.0.113.9"
