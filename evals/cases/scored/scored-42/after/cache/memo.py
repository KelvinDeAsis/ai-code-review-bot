"""In-memory TTL memoization cache."""

from dataclasses import dataclass
from math import isfinite
from typing import Any

from cache.policy import TtlPolicy, is_expired


@dataclass(frozen=True)
class CacheEntry:
    value: Any
    created_at: float
    ttl_sec: float


class TtlMemoCache:
    """Simple key-value cache with per-entry TTL expiration."""

    def __init__(self, policy: TtlPolicy | None = None) -> None:
        self._policy = policy or TtlPolicy()
        self._store: dict[str, CacheEntry] = {}

    def get(self, key: str, now: float) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        if is_expired(entry.created_at, now, entry.ttl_sec, self._policy.grace_sec):
            del self._store[key]
            return None
        return entry.value

    def set(self, key: str, value: Any, now: float, ttl_sec: float | None = None) -> None:
        effective_ttl = self._policy.default_ttl_sec if ttl_sec is None else ttl_sec
        if not isfinite(effective_ttl) or effective_ttl <= 0:
            raise ValueError("ttl_sec must be positive and finite")
        self._store[key] = CacheEntry(value=value, created_at=now, ttl_sec=effective_ttl)
