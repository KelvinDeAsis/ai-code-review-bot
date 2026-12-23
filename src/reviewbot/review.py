"""The review pipeline. It reads no environment and never talks to GitHub."""

from dataclasses import dataclass, field, replace
from typing import Protocol

from pydantic import ValidationError

from reviewbot.diff import right_side_lines
from reviewbot.model import Finding, Findings, ModelError, ModelReply

SUPPORTED = (".py", ".js", ".jsx", ".ts", ".tsx")

_STATUSES = {
    "incomplete": "the reply was cut off at the output limit",
    "failed": "Gemini reported that the request failed",
    "cancelled": "the request was cancelled",
}


@dataclass(frozen=True)
class ChangedFile:
    path: str
    patch: str | None
    status: str = "modified"
    changes: int = 0


@dataclass
class PullRequest:
    title: str
    body: str
    files: list[ChangedFile]


@dataclass
class ReviewResult:
    completed: bool = True
    reason: str = ""  # why the review did not finish
    findings: list[Finding] = field(default_factory=list)
    reviewed: int = 0  # files sent to the model
    unreviewed: list[str] = field(default_factory=list)  # supported files with no readable diff
    dropped: int = 0  # findings that pointed outside the diff
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0


class ModelClient(Protocol):
    def find(self, pr: PullRequest) -> ModelReply: ...


def _has_nothing_to_review(file: ChangedFile) -> bool:
    """A missing patch is expected for deletions, pure renames and new empty files."""
    return file.status == "removed" or (file.status in ("added", "renamed") and not file.changes)


def review(pr: PullRequest, model_client: ModelClient) -> ReviewResult:
    supported = [f for f in pr.files if f.path.endswith(SUPPORTED) and f.status != "removed"]
    files = [f for f in supported if f.patch]
    result = ReviewResult(
        reviewed=len(files),
        unreviewed=[f.path for f in supported if not f.patch and not _has_nothing_to_review(f)],
    )
    if not files:
        return result

    def not_finished(reason: str) -> ReviewResult:
        return replace(result, completed=False, reason=reason)

    try:
        reply = model_client.find(replace(pr, files=files))
    except ModelError as error:
        return not_finished(str(error))

    result.input_tokens = reply.input_tokens
    result.output_tokens = reply.output_tokens
    result.thinking_tokens = reply.thinking_tokens
    if reply.status != "completed":
        fallback = f"the model stopped unexpectedly ({reply.status})"
        return not_finished(_STATUSES.get(reply.status, fallback))
    if not reply.text.strip():
        return not_finished("the model's reply was empty")
    try:
        findings = Findings.model_validate_json(reply.text).findings
    except ValidationError:
        return not_finished("the model's reply was not valid")

    # GitHub rejects the whole review if any one comment is outside the diff.
    lines = {f.path: right_side_lines(f.patch) for f in files}
    result.findings = [f for f in findings if f.line in lines.get(f.path, {})]
    result.dropped = len(findings) - len(result.findings)
    return result
