"""Regression coverage for shared Redis rate-limit key construction."""

from collections import defaultdict
from unittest.mock import Mock

from app.infrastructure.rate_limiter import RateLimiter


def _redis_limiter(namespace: str) -> tuple[RateLimiter, Mock]:
    """Build a deterministic limiter backed by a mock Redis client without opening a network connection."""
    limiter = object.__new__(RateLimiter)
    limiter.limit = 10
    limiter.window_seconds = 60
    limiter.namespace = namespace
    limiter._requests = defaultdict(list)
    remote = Mock()
    remote.incr.return_value = 1
    limiter._redis = remote
    return limiter, remote


def test_redis_rate_limit_key_is_stable_across_limiter_instances() -> None:
    """Use one stable login key across API processes instead of a process-local Python object identity."""
    first, first_remote = _redis_limiter("login")
    second, second_remote = _redis_limiter("login")

    assert first.allow("203.0.113.10")
    assert second.allow("203.0.113.10")
    expected_key = "roadmap:rate:login:203.0.113.10"
    first_remote.incr.assert_called_once_with(expected_key)
    second_remote.incr.assert_called_once_with(expected_key)
