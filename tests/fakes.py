"""Shared test doubles. Nothing here touches the network."""

import json
from typing import Any

from reviewbot.model import ModelReply
from reviewbot.review import ChangedFile, PullRequest

PATCH = (
    "@@ -1,2 +1,3 @@\n def mean(values):\n+    total = sum(values)\n+    return total / len(values)"
)


def finding(**changes: Any) -> dict[str, Any]:
    return {
        "path": "app.py",
        "line": 3,
        "category": "bug",
        "severity": "medium",
        "title": "Empty list crashes",
        "failure": "mean([]) raises ZeroDivisionError.",
        "evidence": "return total / len(values)",
    } | changes


def pull_request(*files: ChangedFile) -> PullRequest:
    return PullRequest(
        title="Add mean", body="", files=list(files) or [ChangedFile("app.py", PATCH)]
    )


class FakeModel:
    def __init__(
        self,
        *findings: dict[str, Any],
        status: str = "completed",
        text: str | None = None,
        error: Exception | None = None,
    ) -> None:
        self.text = json.dumps({"findings": list(findings)}) if text is None else text
        self.status = status
        self.error = error
        self.requests: list[PullRequest] = []

    def count_tokens(self, text: str) -> int:
        return len(text) // 4

    def find(self, pr: PullRequest) -> ModelReply:
        self.requests.append(pr)
        if self.error:
            raise self.error
        return ModelReply(
            self.status, self.text, input_tokens=100, output_tokens=20, thinking_tokens=30
        )
