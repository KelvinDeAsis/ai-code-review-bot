"""Turn a ReviewResult into GitHub text. Everything the model or the PR wrote is untrusted."""

import re
from hashlib import sha256
from typing import Any

from reviewbot.model import Finding
from reviewbot.review import EarlierComment, ReviewResult

TITLE_LIMIT = 150
TEXT_LIMIT = 1000
LIST_LIMIT = 20
REPORT_LIMIT = 60_000  # GitHub rejects a comment over 65,536 characters
MARKER = "<!-- ai-code-review-bot -->"
# Only right after the marker: further down, the comment can quote code from the pull request.
_REVIEWED = re.compile(
    re.escape(MARKER) + r"\r?\n<!-- reviewed: ([0-9a-f]{40,64}) base: ([0-9a-f]{16}) -->\r?\n"
)
# What _finding_text writes. The title and the failure are one line each.
_FINDING = re.compile(
    r"\*\*[A-Z][a-z]+ (?P<category>bug|security): [^\n]*\*\*\n\n[^\n]*\n\n"
    r"(?P<fence>`{3,})\n(?P<evidence>.*)\n(?P=fence)\s*",
    re.DOTALL,
)
ZERO_WIDTH_SPACE = "\u200b"


def clean(text: str, limit: int) -> str:
    """Make text inert: one line of prose with no mentions, references, HTML or links."""
    text = " ".join(text.split())  # one line cannot start a heading, table or link definition
    if len(text) > limit:
        text = text[:limit] + "..."
    text = re.sub(r"([\\`*_\[\]|~$])", r"\\\1", text)
    # GitHub links or renders all of these, some even when escaped. A zero-width space stops it.
    # Most of them work in the middle of a word too, so only the hash rule looks for its edges.
    text = re.sub(r"([@#])", rf"\1{ZERO_WIDTH_SPACE}", text)
    text = re.sub(r"(?i)(gh(?=-\d)|ghsa|cve)-", rf"\1{ZERO_WIDTH_SPACE}-", text)
    text = re.sub(r"(?i)(issues|pull|discussions)/(?=\d)", rf"\1{ZERO_WIDTH_SPACE}/", text)
    text = re.sub(  # a commit hash
        r"(?i)(?<![a-z0-9])([0-9a-f])(?=[0-9a-f]{6,39}(?![a-z0-9]))",
        rf"\1{ZERO_WIDTH_SPACE}",
        text,
    )
    text = text.replace(r"\$", rf"{ZERO_WIDTH_SPACE}\$")  # math
    text = re.sub(r"(?i)(www)\.", rf"\1{ZERO_WIDTH_SPACE}.", text)
    text = text.replace("://", f":{ZERO_WIDTH_SPACE}//")
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fenced(code: str, limit: int) -> str:
    """Put code in a fence longer than any backtick run inside it, so it cannot break out."""
    code = code.replace("\r", "")[:limit]
    longest = max((len(run) for run in re.findall(r"`+", code)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}\n{code}\n{fence}"


def _finding_text(finding: Finding) -> str:
    return (
        f"**{finding.severity.title()} {finding.category}: "
        f"{clean(finding.title, TITLE_LIMIT)}**\n\n"
        f"{clean(finding.failure, TEXT_LIMIT)}\n\n"
        f"{fenced(finding.evidence, TEXT_LIMIT)}"
    )


def read_finding(path: str, body: str) -> EarlierComment | None:
    """The finding in a comment the bot posted before, or None if it is some other comment."""
    match = _FINDING.fullmatch(body.replace("\r\n", "\n"))
    if not match:
        return None
    text = body[: TITLE_LIMIT + 2 * TEXT_LIMIT]
    return EarlierComment(path, match["category"], match["evidence"], text)


def _base_id(base: str) -> str:
    """The base branch as plain hex: a branch name can hold text that would end the HTML comment."""
    return sha256(base.encode()).hexdigest()[:16]


def stored_commit(commit: str, base: str) -> str:
    return f"<!-- reviewed: {commit} base: {_base_id(base)} -->\n"


def last_reviewed(body: str, base: str) -> str:
    """The last commit a status comment says was fully reviewed, or an empty string.

    It only counts for the same base branch: against another one the pull request shows other lines.
    """
    match = _REVIEWED.match(body)
    return match[1] if match and match[2] == _base_id(base) else ""


def build_payload(result: ReviewResult, head_sha: str) -> dict[str, Any]:
    return {
        "commit_id": head_sha,
        "event": "COMMENT",
        "body": (
            f"Automated review: {len(result.findings)} possible problem(s). "
            "It can be wrong or miss things, and does not replace human review."
        ),
        "comments": [
            {"path": f.path, "line": f.line, "side": "RIGHT", "body": _finding_text(f)}
            for f in result.findings
        ],
    }


def _outcome(result: ReviewResult) -> str:
    """The headline. Only a complete review of at least one file may say no problems were found."""
    if not result.completed:
        return f"**The review did not finish:** {clean(result.reason, TEXT_LIMIT)}"
    # Without this, problems in earlier comments would look resolved.
    since = f" in the changes since `{result.since[:7]}`" if result.since else ""
    partial = "**Partly reviewed:** some files were not reviewed, so this is not a clean result."
    if result.findings:
        found = f"Possible problems found{since}: {len(result.findings)}."
        return f"{found}\n\n{partial}" if result.partial else found
    if result.partial:
        return partial
    if not result.reviewed:
        return f"Nothing to review{since}." if since else "No supported files to review."
    # "No problems" is only true if the second check, not the gate, removed every finding.
    if result.off_diff or result.no_evidence:
        return "No findings could be posted."
    return f"No {'new ' if result.duplicates else ''}problems found{since}."


def _dropped(result: ReviewResult) -> str:
    counts = [
        (result.off_diff, "not on a changed line"),
        (result.no_evidence, "without matching code"),
        (len(result.rejected), "by the second check"),
    ]
    parts = ", ".join(f"{count} {why}" for count, why in counts if count)
    return f"Dropped: {parts}." if parts else ""


def _duplicates(result: ReviewResult) -> str:
    count = len(result.duplicates)
    where = "an earlier comment" if count == 1 else "earlier comments"
    return f"Not repeated: {count} already in {where}." if count else ""


def _listed(heading: str, items: list[str]) -> str:
    rows = [f"- {item}" for item in items[:LIST_LIMIT]]
    if len(items) > LIST_LIMIT:
        rows.append(f"- and {len(items) - LIST_LIMIT} more")
    return f"{heading}\n\n" + "\n".join(rows)


def _report(
    result: ReviewResult,
    model: str = "",
    commit: str = "",
    note: str = "",
    list_findings: bool = False,
) -> str:
    """The body shared by the job summary and the status comment."""
    parts = ["## AI code review", _outcome(result)]
    if note:
        parts.append(note)
    if result.completed and result.reviewed:
        names = [clean(path, TITLE_LIMIT) for path in result.reviewed]
        parts.append(_listed(f"Files reviewed: {len(names)}", names))
    left_out = [
        f"{clean(path, TITLE_LIMIT)}: {reason}"
        for path, reason in result.unreviewed + result.skipped
    ]
    if left_out:
        parts.append(_listed(f"Files not reviewed: {len(left_out)}", left_out))
    if result.other_files:
        parts.append(f"Also not reviewed: {result.other_files} files of other types.")
    if result.file_limit:
        parts.append("GitHub did not list every changed file, so the rest were not reviewed.")
    if dropped := _dropped(result):
        parts.append(dropped)
    if duplicates := _duplicates(result):
        parts.append(duplicates)
    details = []
    if model:
        details.append(f"Model: {clean(model, TITLE_LIMIT)}")
    if commit:
        details.append(f"Commit: {commit[:7]}")
    if result.input_tokens:
        details.append(
            f"Tokens: {result.input_tokens} in, {result.output_tokens} out, "
            f"{result.thinking_tokens} thinking."
        )
    if details:
        parts.append("  \n".join(details))
    if list_findings:
        length = sum(len(part) + 2 for part in parts)
        for shown, f in enumerate(result.findings):
            text = f"### {clean(f.path, TITLE_LIMIT)}:{f.line}\n\n{_finding_text(f)}"
            length += len(text) + 2
            if length > REPORT_LIMIT:
                parts.append(f"{len(result.findings) - shown} more findings not shown.")
                break
            parts.append(text)
    return "\n\n".join(parts) + "\n"


def render_summary(
    result: ReviewResult,
    model: str = "",
    commit: str = "",
    note: str = "",
    list_findings: bool = False,
) -> str:
    """The job summary."""
    return _report(result, model, commit, note, list_findings)


def render_comment(
    result: ReviewResult,
    model: str = "",
    commit: str = "",
    note: str = "",
    list_findings: bool = False,
    reviewed: str = "",
    base: str = "",
) -> str:
    """The status comment: the marker that identifies it, then the same report.

    `reviewed` is the last commit fully reviewed against `base`, where the next review starts.
    """
    stored = stored_commit(reviewed, base) if reviewed else ""
    return f"{MARKER}\n{stored}{_report(result, model, commit, note, list_findings)}"
