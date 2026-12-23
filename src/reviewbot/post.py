"""Turn a ReviewResult into GitHub text. Everything the model or the PR wrote is untrusted."""

import re
from typing import Any

from reviewbot.model import Finding
from reviewbot.review import ReviewResult

TITLE_LIMIT = 150
TEXT_LIMIT = 1000
ZERO_WIDTH_SPACE = "\u200b"


def clean(text: str, limit: int) -> str:
    """Make text inert: one line of prose with no mentions, references, HTML or links."""
    text = " ".join(text.split())  # one line cannot start a heading, table or link definition
    if len(text) > limit:
        text = text[:limit] + "..."
    text = re.sub(r"([\\`*_\[\]|~$])", r"\\\1", text)
    # A zero-width space stops @mentions, #123 and GH-1 references and bare-URL autolinks.
    text = re.sub(r"([@#])", rf"\1{ZERO_WIDTH_SPACE}", text)
    text = re.sub(r"(?i)\b(gh)-", rf"\1{ZERO_WIDTH_SPACE}-", text)
    text = re.sub(r"(?i)\b(www)\\?\.", rf"\1{ZERO_WIDTH_SPACE}.", text)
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


def render_summary(result: ReviewResult, note: str = "", list_findings: bool = False) -> str:
    """The job summary. Only a complete read of at least one file may say no problems were found."""
    parts = ["## AI code review"]
    if not result.completed:
        parts.append(f"**The review did not finish:** {clean(result.reason, TEXT_LIMIT)}")
    elif result.findings:
        parts.append(f"Possible problems found: {len(result.findings)}.")
    elif result.unreviewed:
        parts.append("Some files could not be reviewed. Nothing to report for the rest.")
    elif not result.reviewed:
        parts.append("No supported files to review.")
    elif result.dropped:
        parts.append("No findings could be posted.")
    else:
        parts.append("No problems found.")
    if note:
        parts.append(note)
    if result.unreviewed:
        names = "\n".join(f"- {clean(path, TITLE_LIMIT)}" for path in result.unreviewed)
        parts.append(f"Not reviewed (GitHub sent no diff):\n\n{names}")
    if result.dropped:
        parts.append(f"{result.dropped} findings dropped because they were not on a diff line.")
    if result.input_tokens:
        parts.append(
            f"Tokens: {result.input_tokens} in, {result.output_tokens} out, "
            f"{result.thinking_tokens} thinking."
        )
    if list_findings:
        parts += [
            f"### {clean(f.path, TITLE_LIMIT)}:{f.line}\n\n{_finding_text(f)}"
            for f in result.findings
        ]
    return "\n\n".join(parts) + "\n"
