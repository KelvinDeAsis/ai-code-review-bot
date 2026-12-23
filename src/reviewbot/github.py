"""The three GitHub REST calls the bot needs."""

from typing import Any

import httpx

PAGE_SIZE = 100
MAX_PAGES = 30  # GitHub lists at most 3,000 files for a pull request


class GitHubClient:
    def __init__(
        self,
        token: str,
        repo: str,
        api_url: str = "https://api.github.com",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._http = httpx.Client(
            base_url=f"{api_url}/repos/{repo}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=30,
            transport=transport,
        )

    def _send(self, method: str, url: str, **kwargs: Any) -> Any:
        response = self._http.request(method, url, **kwargs)
        response.raise_for_status()
        return response.json()

    def get_pull(self, number: int) -> dict[str, Any]:
        pull: dict[str, Any] = self._send("GET", f"/pulls/{number}")
        return pull

    def list_files(self, number: int) -> list[dict[str, Any]]:
        files: list[dict[str, Any]] = []
        for page in range(1, MAX_PAGES + 1):
            batch = self._send(
                "GET", f"/pulls/{number}/files", params={"per_page": PAGE_SIZE, "page": page}
            )
            files += batch
            if len(batch) < PAGE_SIZE:
                break
        return files

    def create_review(self, number: int, payload: dict[str, Any]) -> None:
        self._send("POST", f"/pulls/{number}/reviews", json=payload)
