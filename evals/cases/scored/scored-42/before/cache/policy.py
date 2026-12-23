"""TTL expiration policy helpers."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class TtlPolicy:
    default_ttl_sec: float = 300.0

    def __post_init__(self) -> None:
        if not isfinite(self.default_ttl_sec) or self.default_ttl_sec <= 0:
            raise ValueError("default_ttl_sec must be positive and finite")


def is_expired(created_at: float, now: float, ttl_sec: float) -> bool:
    """Return True when a cached entry has exceeded its TTL."""
    return (now - created_at) >= ttl_sec
