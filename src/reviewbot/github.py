"""The GitHub REST calls the bot needs."""

import base64
from typing import Any

import httpx

PAGE_SIZE = 100
MAX_PAGES = 30  # GitHub lists at most 3,000 files for a pull request
MAX_FILES = PAGE_SIZE * MAX_PAGES
MAX_COMPARED_FILES = 300  # GitHub lists at most this many for a comparison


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
        return self._list(f"/pulls/{number}/files")

    def compare(self, base: str, head: str) -> dict[str, Any]:
        """What changed between two commits. One commit per page, because only files are used."""
        comparison: dict[str, Any] = self._send(
            "GET", f"/compare/{base}...{head}", params={"per_page": 1}
        )
        return comparison

    def _list(self, url: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for page in range(1, MAX_PAGES + 1):
            batch = self._send("GET", url, params={"per_page": PAGE_SIZE, "page": page})
            items += batch
            if len(batch) < PAGE_SIZE:
                break
        return items

    def get_tree(self, sha: str) -> dict[str, tuple[str, str, int]]:
        """path -> (git mode, object SHA, size). A very large tree is cut short by GitHub."""
        tree = self._send("GET", f"/git/trees/{sha}", params={"recursive": 1})["tree"]
        return {e["path"]: (e["mode"], e["sha"], e.get("size", 0)) for e in tree}

    def get_blob(self, sha: str) -> str | None:
        """A file's text, or None if it is not UTF-8 or GitHub did not send it."""
        blob = self._send("GET", f"/git/blobs/{sha}")
        if blob.get("encoding") != "base64":
            return None
        try:
            return base64.b64decode(blob["content"]).decode()
        except ValueError:
            return None

    def list_comments(self, number: int) -> list[dict[str, Any]]:
        return self._list(f"/issues/{number}/comments")

    def list_review_comments(self, number: int) -> list[dict[str, Any]]:
        """The comments on lines of the diff, from every review."""
        return self._list(f"/pulls/{number}/comments")

    def create_comment(self, number: int, body: str) -> None:
        self._send("POST", f"/issues/{number}/comments", json={"body": body})

    def update_comment(self, comment_id: int, body: str) -> None:
        self._send("PATCH", f"/issues/comments/{comment_id}", json={"body": body})

    def create_review(self, number: int, payload: dict[str, Any]) -> None:
        self._send("POST", f"/pulls/{number}/reviews", json=payload)
