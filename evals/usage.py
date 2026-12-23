"""Count every request to Gemini, pace them, and stop before a limit is passed."""

import json
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

PACIFIC = ZoneInfo("America/Los_Angeles")  # Google resets the daily limits at midnight there
DEFAULT_PER_MINUTE = 5  # used until the account's own limit is filled in


class StopRun(Exception):
    """No more reviews can be made now. The review in progress is not recorded."""


class Usage:
    """Requests per Pacific day and model, saved after each one."""

    def __init__(
        self,
        path: Path,
        per_day: Mapping[str, int | None],
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._path = path
        self._per_day = per_day
        self._now = now
        self._days: dict[str, dict[str, int]] = (
            json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        )

    def reserve(self, model: str) -> None:
        """Count one request before it is sent, or refuse it."""
        day = self._now().astimezone(PACIFIC).date().isoformat()
        models = self._days.setdefault(day, {})
        limit = self._per_day.get(model)
        if limit is not None and models.get(model, 0) >= limit:
            raise StopRun(f"{model} has used its {limit} requests for {day} (Pacific time)")
        models[model] = models.get(model, 0) + 1
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._days, indent=2) + "\n", encoding="utf-8")


class MeteredTransport(httpx.BaseTransport):
    """Sits under the bot's own client, so retries are counted and paced too."""

    def __init__(
        self,
        inner: httpx.BaseTransport,
        usage: Usage,
        model: str,
        per_minute: int | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._inner = inner
        self._usage = usage
        self._model = model
        self._gap = 60 / (per_minute or DEFAULT_PER_MINUTE)
        self._sleep = sleep
        self._clock = clock
        self._last: float | None = None
        self.waited = 0.0  # seconds spent pacing, which real use does not have

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if not request.url.path.endswith("/interactions"):  # counting tokens is not limited
            return self._inner.handle_request(request)
        if self._last is not None and (wait := self._last + self._gap - self._clock()) > 0:
            self._sleep(wait)
            self.waited += wait
        self._usage.reserve(self._model)
        self._last = self._clock()
        response = self._inner.handle_request(request)
        if response.status_code == 429:
            response.read()
            if "quota_exceeded" in response.text:
                raise StopRun(f"Google says {self._model} has no free requests left today")
        if response.status_code in (401, 403):
            raise StopRun(f"Google rejected the API key (HTTP {response.status_code})")
        return response
