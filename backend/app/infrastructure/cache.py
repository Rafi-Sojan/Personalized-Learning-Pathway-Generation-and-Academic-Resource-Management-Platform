import json
from functools import lru_cache
from typing import Callable, TypeVar

from app.infrastructure.redis_client import RedisClient

T = TypeVar("T")
redis_cache = RedisClient()


def concept_list_key(user_id: str, course_id: str | None, syllabus_only: bool) -> str:
    """Identify the exact owner, course scope and source filter for a cached concept list."""
    return f"concepts:{user_id}:{course_id or 'all'}:{'syllabus' if syllabus_only else 'all-sources'}"


def invalidate_concept_lists(user_id: str, *course_ids: str) -> None:
    """Discard all owner-wide lists and the lists for each affected course."""
    for scope in (None, *course_ids):
        for syllabus_only in (False, True):
            redis_cache.delete(concept_list_key(user_id, scope, syllabus_only))


def get_json(key: str) -> object | None:
    """Read and decode a cached JSON value, returning no value on cache failure or miss."""
    value = redis_cache.get(key)
    if value is None:
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        redis_cache.delete(key)
        return None


def set_json(key: str, value: object, expire: int = 60) -> None:
    """Serialize and store a cache value with a bounded lifetime."""
    redis_cache.set(key, json.dumps(value, default=str, sort_keys=True), expire=expire)


def invalidate_prefix(prefix: str) -> None:
    """Remove cache entries associated with a write-invalidated key prefix."""
    # Redis key scans are deliberately optional; local fallback values are cleared by exact keys.
    client = getattr(redis_cache, "_redis", None)
    if client is not None:
        for key in client.scan_iter(match=f"{prefix}*"):
            client.delete(key)


def cached(func: Callable[..., T]) -> Callable[..., T]:
    """Wrap a JSON-returning function with a best-effort cache and transparent fallback."""
    return lru_cache(maxsize=128)(func)
