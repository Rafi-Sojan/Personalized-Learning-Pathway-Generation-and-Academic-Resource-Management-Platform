"""Regression coverage for Redis fallback expiry and recovery behavior."""

from time import monotonic
from unittest.mock import Mock

from app.infrastructure.redis_client import RedisClient


def _fallback_client() -> RedisClient:
    """Construct an isolated client without opening a Redis connection during deterministic tests."""
    client = object.__new__(RedisClient)
    client._values = {}
    client._expires_at = {}
    client._redis = None
    return client


def test_process_local_fallback_honors_expiry_for_values_and_counters() -> None:
    """Prevent a Redis outage from turning finite cache or rate-limit keys into permanent local state."""
    client = _fallback_client()

    client.set("courses:learner", "cached", expire=60)
    assert client.get("courses:learner") == "cached"
    client._expires_at["courses:learner"] = monotonic() - 1
    assert client.get("courses:learner") is None
    assert "courses:learner" not in client._values

    assert client.increment("rate:learner", expire=60) == 1
    client._expires_at["rate:learner"] = monotonic() - 1
    assert client.increment("rate:learner", expire=60) == 1

    client.set("discard", "value", expire=0)
    assert client.get("discard") is None


def test_successful_remote_mutations_clear_stale_fallback_state() -> None:
    """Avoid resurrecting stale local values when Redis recovers after a temporary outage."""
    client = _fallback_client()
    remote = Mock()
    remote.incr.return_value = 2
    client._redis = remote

    client._values["courses:learner"] = "stale"
    client._expires_at["courses:learner"] = monotonic() + 60
    client.set("courses:learner", "fresh", expire=60)
    assert "courses:learner" not in client._values
    assert "courses:learner" not in client._expires_at

    client._values["concepts:learner"] = "stale"
    client._expires_at["concepts:learner"] = monotonic() + 60
    client.delete("concepts:learner")
    assert "concepts:learner" not in client._values

    client._values["rate:learner"] = "1"
    client._expires_at["rate:learner"] = monotonic() + 60
    assert client.increment("rate:learner", expire=60) == 2
    assert "rate:learner" not in client._values
