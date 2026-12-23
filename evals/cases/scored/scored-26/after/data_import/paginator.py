"""Paginated row reader for scheduled data imports."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class ImportPageResult:
    rows: list[dict]
    pages_fetched: int
    hit_page_limit: bool


def read_all_rows(
    fetch_batch: Callable[[int, int], list[dict]],
    *,
    page_size: int = 100,
    start_page: int = 1,
    max_pages: int = 50,
) -> ImportPageResult:
    """Fetch rows using 1-based page numbers until exhausted or capped."""
    if page_size <= 0:
        raise ValueError("page_size must be positive")
    if start_page < 1:
        raise ValueError("start_page must be >= 1")
    if max_pages <= 0:
        raise ValueError("max_pages must be positive")

    collected: list[dict] = []
    pages_fetched = 0
    hit_page_limit = False

    for page in range(start_page, start_page + max_pages):
        offset = page * page_size
        batch = fetch_batch(offset, page_size)
        pages_fetched += 1
        if not batch:
            break
        collected.extend(batch)
        if len(batch) < page_size:
            break
    else:
        hit_page_limit = True

    return ImportPageResult(
        rows=collected,
        pages_fetched=pages_fetched,
        hit_page_limit=hit_page_limit,
    )
