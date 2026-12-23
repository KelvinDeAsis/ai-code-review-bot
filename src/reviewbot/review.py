"""The review pipeline. It reads no environment and never talks to GitHub."""

from dataclasses import dataclass, field, replace
from typing import Protocol

from pydantic import BaseModel, ValidationError

from reviewbot import budget, filters
from reviewbot.diff import right_side_lines
from reviewbot.evidence import haystacks, is_quoted
from reviewbot.model import Finding, Findings, ModelError, ModelReply, Verdicts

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
    mode: str = ""  # git file mode; empty when unknown
    content: str | None = None  # the file at the head commit; None means review the diff alone


@dataclass
class PullRequest:
    title: str
    body: str
    files: list[ChangedFile]
    file_limit_reached: bool = False  # GitHub listed only some of the changed files


@dataclass
class ReviewResult:
    completed: bool = True
    reason: str = ""  # why the review did not finish
    findings: list[Finding] = field(default_factory=list)
    reviewed: list[str] = field(default_factory=list)  # files sent to the model
    skipped: list[tuple[str, str]] = field(default_factory=list)  # (path, reason), on purpose
    unreviewed: list[tuple[str, str]] = field(default_factory=list)  # (path, reason), missed
    other_files: int = 0  # files of types the bot does not read
    file_limit: bool = False
    before_check: list[Finding] = field(default_factory=list)  # what the second call was asked
    rejected: list[tuple[Finding, str]] = field(default_factory=list)  # with the model's reason
    off_diff: int = 0  # findings that pointed outside the diff
    no_evidence: int = 0  # findings whose quoted code could not be found
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0

    @property
    def partial(self) -> bool:
        """True when something that should have been reviewed was not."""
        return bool(self.unreviewed) or self.file_limit


class ModelClient(Protocol):
    def count_tokens(self, text: str) -> int: ...

    def find(self, pr: PullRequest) -> ModelReply: ...

    def check(self, pr: PullRequest, findings: list[Finding]) -> ModelReply: ...


def _has_nothing_to_review(file: ChangedFile) -> bool:
    """A missing patch is expected for deletions, pure renames and new empty files."""
    return file.status == "removed" or (file.status in ("added", "renamed") and not file.changes)


def is_supported(file: ChangedFile) -> bool:
    """A file of a type the bot reads that still exists after the change."""
    return file.path.endswith(filters.SUPPORTED) and file.status != "removed"


def _sort_files(pr: PullRequest, result: ReviewResult) -> list[ChangedFile]:
    """Record what is left out and why, and return the files that can be reviewed."""
    files = []
    for file in pr.files:
        if not is_supported(file):
            result.other_files += file.status != "removed"
        elif reason := filters.skip_reason(file.path, file.mode):
            result.skipped.append((file.path, reason))
        elif file.patch:
            files.append(file)
        elif not _has_nothing_to_review(file):
            result.unreviewed.append((file.path, "GitHub sent no diff"))
    return files


def review(pr: PullRequest, model_client: ModelClient) -> ReviewResult:
    result = ReviewResult(file_limit=pr.file_limit_reached)
    candidates = _sort_files(pr, result)
    if not candidates:
        return result

    def not_finished(reason: str) -> ReviewResult:
        return replace(result, completed=False, reason=reason)

    files = budget.fit(replace(pr, files=candidates), model_client)
    result.reviewed = [f.path for f in files]
    result.unreviewed += [
        (f.path, "too large for the review budget")
        for f in candidates
        if f.path not in result.reviewed
    ]
    if not files:
        return not_finished("the change is too large to review")

    try:
        reply = model_client.find(replace(pr, files=files))
        findings = _read(result, reply, Findings).findings
    except ModelError as error:
        return not_finished(str(error))

    found = _evidence_gate(result, findings, files, candidates)
    if not found:
        return result
    result.before_check = found
    cited = {f.path for f in found}
    try:
        _double_check(
            result, replace(pr, files=[f for f in files if f.path in cited]), found, model_client
        )
    except ModelError as error:
        count = (
            "1 possible problem was" if len(found) == 1 else f"{len(found)} possible problems were"
        )
        return not_finished(f"{count} found but could not be double-checked: {error}")
    return result


def _read[Reply: BaseModel](result: ReviewResult, reply: ModelReply, shape: type[Reply]) -> Reply:
    """Count the tokens, then accept the reply only if it is complete and well formed."""
    result.input_tokens += reply.input_tokens
    result.output_tokens += reply.output_tokens
    result.thinking_tokens += reply.thinking_tokens
    if reply.status != "completed":
        fallback = f"the model stopped unexpectedly ({reply.status})"
        raise ModelError(_STATUSES.get(reply.status, fallback))
    if not reply.text.strip():
        raise ModelError("the model's reply was empty")
    try:
        return shape.model_validate_json(reply.text)
    except ValidationError:
        raise ModelError("the model's reply was not valid") from None


def _evidence_gate(
    result: ReviewResult,
    findings: list[Finding],
    sent: list[ChangedFile],
    candidates: list[ChangedFile],
) -> list[Finding]:
    """Keep findings that point at a diff line and quote code that is really there."""
    # GitHub rejects the whole review if any one comment is outside the diff.
    lines = {f.path: right_side_lines(f.patch) for f in sent}
    on_diff = [f for f in findings if f.line in lines.get(f.path, {})]
    result.off_diff = len(findings) - len(on_diff)

    # The candidates still have the full content of files that were sent as a diff alone.
    cited = {f.path for f in on_diff}
    hay = {f.path: haystacks(f.path, f.patch, f.content) for f in candidates if f.path in cited}
    backed = [f for f in on_diff if f.failure.strip() and is_quoted(f.evidence, hay[f.path])]
    result.no_evidence = len(on_diff) - len(backed)
    return backed


def _double_check(
    result: ReviewResult, pr: PullRequest, found: list[Finding], model_client: ModelClient
) -> None:
    """A second call tries to disprove the findings; only those it keeps are posted."""
    verdicts = _read(result, model_client.check(pr, found), Verdicts).verdicts
    if sorted(v.id for v in verdicts) != list(range(1, len(found) + 1)):
        raise ModelError("the model's reply was not valid")
    by_id = {v.id: v for v in verdicts}
    for number, finding in enumerate(found, start=1):
        if by_id[number].verdict == "keep":
            result.findings.append(finding)
        else:
            result.rejected.append((finding, by_id[number].reason))
