"""Entry point for the Action: read the event, review the pull request, post the result."""

import contextlib
import json
import os
import sys
import traceback
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import httpx

from reviewbot import filters
from reviewbot.github import MAX_FILES, GitHubClient
from reviewbot.model import GeminiModel
from reviewbot.post import MARKER, build_payload, render_comment, render_summary
from reviewbot.review import (
    ChangedFile,
    ModelClient,
    PullRequest,
    ReviewResult,
    is_supported,
    review,
)

MAX_BLOB_BYTES = 1_000_000  # larger files are reviewed from the diff alone
MAX_CONTENT_FILES = 200  # each needs its own GitHub request; the rest use the diff alone


@dataclass(frozen=True)
class Outcome:
    summary: str
    finished: bool = True
    skipped: str = ""  # why nothing was reviewed


def skip_reason(
    event_name: str, event: Mapping[str, Any], api_key: str, allow_private: str
) -> str | None:
    """Why this run should do nothing, or None to review."""
    pr = event.get("pull_request")
    if event_name != "pull_request" or not pr:
        return "this action only runs on pull_request events."
    if pr["draft"]:
        return "the pull request is a draft."
    # Forks and Dependabot are checked before the key: a missing key does not mean a fork.
    head_repo = pr["head"].get("repo")
    if not head_repo or head_repo["full_name"] != pr["base"]["repo"]["full_name"]:
        return "pull requests from a fork are not reviewed."
    if pr["user"]["login"] == "dependabot[bot]":
        return "Dependabot pull requests are not reviewed."
    private = (event.get("repository") or {}).get("private")
    if private is not False and allow_private != "true":
        return (
            "this repository is private, or its visibility is unknown. On Google's free tier the "
            "code sent for review may be used to improve Google's products and read by people "
            'there. To review it anyway, set allow-private-repos to "true".'
        )
    if not api_key:
        return "no Gemini API key was provided."
    return None


def _pull_request(github: GitHubClient, number: int, pull: Mapping[str, Any]) -> PullRequest:
    listed = github.list_files(number)
    files = [
        ChangedFile(f["filename"], f.get("patch"), f["status"], f.get("changes", 0)) for f in listed
    ]
    return PullRequest(
        title=pull["title"],
        body=pull["body"] or "",
        files=_with_contents(github, pull["head"]["sha"], files),
        file_limit_reached=len(listed) >= MAX_FILES and pull.get("changed_files") != len(listed),
    )


def _with_contents(github: GitHubClient, sha: str, files: list[ChangedFile]) -> list[ChangedFile]:
    """Add each file's git mode, and the text of those that will be reviewed.

    Anything that cannot be read is reviewed from its diff alone.
    """
    if not any(is_supported(f) for f in files):
        return files
    try:
        tree = github.get_tree(sha)
    except httpx.HTTPError:
        return files

    fetches = iter(range(MAX_CONTENT_FILES))

    def complete(file: ChangedFile) -> ChangedFile:
        if not is_supported(file) or file.path not in tree:
            return file
        mode, blob, size = tree[file.path]
        content = None
        wanted = file.patch and size <= MAX_BLOB_BYTES and not filters.skip_reason(file.path, mode)
        if wanted and next(fetches, None) is not None:
            with contextlib.suppress(httpx.HTTPError):
                content = github.get_blob(blob)
        return replace(file, mode=mode, content=content)

    return [complete(f) for f in files]


def _publish_status(github: GitHubClient, number: int, body: str) -> None:
    """Update the bot's one comment on the pull request, or create it."""
    for comment in github.list_comments(number):
        user = comment.get("user") or {}
        # Only our own: anyone can copy the marker into a comment.
        if (
            user.get("login") == "github-actions[bot]"
            and user.get("type") == "Bot"
            and (comment.get("body") or "").startswith(MARKER)
        ):
            github.update_comment(comment["id"], body)
            return
    github.create_comment(number, body)


def run(
    env: Mapping[str, str],
    transport: httpx.BaseTransport | None,
    make_model: Callable[[str, str], ModelClient],
) -> Outcome:
    """Do the whole job."""
    event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    # Stripped because an HTTP library may quote a malformed header value in its error.
    api_key = env.get("REVIEWBOT_API_KEY", "").strip()
    reason = skip_reason(
        env.get("GITHUB_EVENT_NAME", ""),
        event,
        api_key,
        env.get("REVIEWBOT_ALLOW_PRIVATE_REPOS", ""),
    )
    if reason:
        return Outcome(f"## AI code review\n\nSkipped: {reason}\n", skipped=reason)

    number = event["pull_request"]["number"]
    model = env["REVIEWBOT_MODEL"]
    github = GitHubClient(
        env["REVIEWBOT_GITHUB_TOKEN"].strip(),
        env["GITHUB_REPOSITORY"],
        env.get("GITHUB_API_URL", "https://api.github.com"),
        transport,
    )
    commit = ""
    try:
        # Read the head SHA now, next to the file list, so comments match the diff reviewed.
        pull = github.get_pull(number)
        commit = pull["head"]["sha"]
        result = review(_pull_request(github, number, pull), make_model(api_key, model))
    except httpx.HTTPError as error:
        reason = f"could not read the pull request from GitHub ({_describe(error)})"
        result = ReviewResult(completed=False, reason=reason)
    except Exception as error:
        result = _internal_error(error)

    note, rejected = "", False
    if result.findings:
        try:
            github.create_review(number, build_payload(result, commit))
        except httpx.HTTPError as error:
            note = f"GitHub did not accept the review ({_describe(error)}). The findings are below."
            rejected = True

    summary = render_summary(result, model, commit, note, rejected)
    try:
        _publish_status(github, number, render_comment(result, model, commit, note, rejected))
    except httpx.HTTPError as error:
        summary += f"\nThe status comment could not be written ({_describe(error)}).\n"
    return Outcome(summary, finished=result.completed)


def _internal_error(error: Exception) -> ReviewResult:
    # Frames only: an exception message could quote a request header.
    traceback.print_tb(error.__traceback__)
    return ReviewResult(completed=False, reason=f"internal error ({type(error).__name__})")


def _describe(error: httpx.HTTPError) -> str:
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    return type(error).__name__


def main(
    env: Mapping[str, str] = os.environ,
    *,
    transport: httpx.BaseTransport | None = None,
    make_model: Callable[[str, str], ModelClient] = GeminiModel,
) -> int:
    """Always returns 0, so a failed review never blocks a merge."""
    try:
        outcome = run(env, transport, make_model)
    except Exception as error:
        result = _internal_error(error)
        outcome = Outcome(render_summary(result), finished=False)
    # Workflow commands print only our own constant text, never PR or model text.
    if outcome.skipped:
        print(f"::notice::Skipped: {outcome.skipped}")
    if not outcome.finished:
        print("::warning::The AI code review did not finish. See the job summary.")
    if path := env.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as file:
            file.write(outcome.summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
