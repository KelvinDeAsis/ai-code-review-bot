"""Paginated row reader for scheduled data imports."""

from __future__ import annotations

from typing import Callable


def read_all_rows(
    fetch_batch: Callable[[int, int], list[dict]],
    *,
    page_size: int = 100,
    max_pages: int = 50,
) -> list[dict]:
    """Fetch rows sequentially until a short page or max_pages is reached."""
    if page_size <= 0:
        raise ValueError("page_size must be positive")
    if max_pages <= 0:
        raise ValueError("max_pages must be positive")

    collected: list[dict] = []
    offset = 0
    for _ in range(max_pages):
        batch = fetch_batch(offset, page_size)
        if not batch:
            break
        collected.extend(batch)
        if len(batch) < page_size:
            break
        offset += len(batch)
    return collected
