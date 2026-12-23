"""Shared test doubles. Nothing here touches the network."""

import json
from collections.abc import Mapping
from typing import Any

from reviewbot.model import Finding, ModelReply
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
        verdicts: tuple[str, ...] | None = None,  # default: keep every finding
        check_text: str | None = None,
        check_status: str = "completed",
        check_error: Exception | None = None,
    ) -> None:
        self.text = json.dumps({"findings": list(findings)}) if text is None else text
        self.status = status
        self.error = error
        self.requests: list[PullRequest] = []
        self.verdicts = verdicts
        self.check_text = check_text
        self.check_status = check_status
        self.check_error = check_error
        self.checks: list[tuple[PullRequest, list[Finding]]] = []
        self.repeats: Mapping[int, list[str]] | None = None

    def count_tokens(self, text: str) -> int:
        return len(text) // 4

    def find(self, pr: PullRequest) -> ModelReply:
        self.requests.append(pr)
        if self.error:
            raise self.error
        return ModelReply(
            self.status, self.text, input_tokens=100, output_tokens=20, thinking_tokens=30
        )

    def check(
        self,
        pr: PullRequest,
        findings: list[Finding],
        repeats: Mapping[int, list[str]] | None = None,
    ) -> ModelReply:
        self.checks.append((pr, findings))
        self.repeats = repeats
        if self.check_error:
            raise self.check_error
        verdicts = self.verdicts or ("keep",) * len(findings)
        text = self.check_text
        if text is None:
            text = verdicts_text(*verdicts)
        return ModelReply(
            self.check_status, text, input_tokens=10, output_tokens=2, thinking_tokens=3
        )


def verdicts_text(*verdicts: str, ids: tuple[int, ...] | None = None) -> str:
    ids = ids or tuple(range(1, len(verdicts) + 1))
    return json.dumps(
        {
            "verdicts": [
                {"id": i, "verdict": v, "reason": f"SECRET-REASON-{i}"}
                for i, v in zip(ids, verdicts, strict=True)
            ]
        }
    )
