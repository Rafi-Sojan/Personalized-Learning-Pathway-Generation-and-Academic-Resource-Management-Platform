from time import monotonic

from app.core.config import settings


class RedisClient:
    """Redis client with an in-memory fallback for local development."""

    def __init__(self) -> None:
        """Create a Redis connection when configured and prepare the local fallback store."""
        self._values: dict[str, str] = {}
        self._expires_at: dict[str, float] = {}
        self._redis = None
        try:
            import redis
            client = redis.from_url(settings.redis_url, socket_connect_timeout=0.2, socket_timeout=0.2)
            client.ping()
            self._redis = client
        except Exception:
            self._redis = None

    def _fallback_value(self, key: str) -> str | None:
        """Read one local value and remove it when its configured monotonic expiry has elapsed."""
        expires_at = self._expires_at.get(key)
        if expires_at is not None and expires_at <= monotonic():
            self._values.pop(key, None)
            self._expires_at.pop(key, None)
            return None
        return self._values.get(key)

    def _clear_fallback(self, key: str) -> None:
        """Remove stale process-local state once Redis has accepted a mutation or a key is deleted."""
        self._values.pop(key, None)
        self._expires_at.pop(key, None)

    def get(self, key: str) -> str | None:
        """Read a key from Redis or return its non-expired process-local fallback value."""
        if self._redis is not None:
            try:
                value = self._redis.get(key)
                return value.decode() if value else None
            except Exception:
                pass
        return self._fallback_value(key)

    def set(self, key: str, value: str, expire: int | None = None) -> None:
        """Write a value with an optional expiry, preserving fallback behavior on Redis errors."""
        if expire is not None and expire <= 0:
            self.delete(key)
            return
        if self._redis is not None:
            try:
                self._redis.set(key, value, ex=expire)
                self._clear_fallback(key)
                return
            except Exception:
                pass
        self._values[key] = value
        if expire is None:
            self._expires_at.pop(key, None)
        else:
            self._expires_at[key] = monotonic() + expire

    def delete(self, key: str) -> None:
        """Delete a key from the remote cache and local fallback store."""
        if self._redis is not None:
            try:
                self._redis.delete(key)
            except Exception:
                pass
        self._clear_fallback(key)

    def increment(self, key: str, expire: int | None = None) -> int:
        """Atomically increment a key when possible and maintain its configured expiry."""
        if self._redis is not None:
            try:
                value = int(self._redis.incr(key))
                if value == 1 and expire:
                    self._redis.expire(key, expire)
                self._clear_fallback(key)
                return value
            except Exception:
                pass
        value = int(self._fallback_value(key) or "0") + 1
        self._values[key] = str(value)
        if value == 1 and expire is not None and expire > 0:
            self._expires_at[key] = monotonic() + expire
        return value
