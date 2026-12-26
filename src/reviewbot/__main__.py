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
from reviewbot.diff import shared_changes
from reviewbot.github import MAX_COMPARED_FILES, GitHubClient
from reviewbot.model import GeminiModel
from reviewbot.post import (
    MARKER,
    build_payload,
    last_reviewed,
    read_finding,
    render_comment,
    render_summary,
)
from reviewbot.review import (
    ChangedFile,
    ModelClient,
    PullRequest,
    ReviewResult,
    has_nothing_to_review,
    is_supported,
    review,
)

MAX_BLOB_BYTES = 1_000_000  # larger files are reviewed from the diff alone
MAX_CONTENT_FILES = 200  # each needs its own GitHub request; the rest use the diff alone

PRIVATE = (
    "this repository is private, or its visibility is unknown. On Google's free tier the "
    "code sent for review may be used to improve Google's products and read by people "
    'there. To review it anyway, set allow-private-repos to "true".'
)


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
    if _is_private(event.get("repository")) and allow_private != "true":
        return PRIVATE
    if not api_key:
        return "no Gemini API key was provided."
    return None


def _is_private(repository: Mapping[str, Any] | None) -> bool:
    """Whether it is private, or not known to be public."""
    return (repository or {}).get("private") is not False


def _moved(pull: Mapping[str, Any], commit: str, base: str) -> str:
    """Why a review of `commit` against `base` no longer fits the pull request, if so."""
    if pull["head"]["sha"] != commit:
        return "a newer commit was pushed during the review. Nothing was posted."
    if pull["base"]["ref"] != base:
        return "the base branch changed during the review. Nothing was posted."
    return ""


def _pull_request(
    github: GitHubClient, number: int, pull: Mapping[str, Any], last: str
) -> PullRequest:
    """Read the pull request, or only what changed after `last` when that can be told."""
    head = pull["head"]["sha"]
    listed = github.list_files(number)
    files = [_changed_file(f) for f in listed]
    newer = _changed_since(github, last, head) if last else None
    if newer is not None:
        files = [new for f in files if f.path in newer and (new := _only_new(f, newer[f.path]))]
    comments = [
        read_finding(c["path"], c.get("body") or "")
        for c in github.list_review_comments(number)
        if _is_own(c)
    ]
    return PullRequest(
        title=pull["title"],
        body=pull["body"] or "",
        files=_with_contents(github, head, files),
        file_limit_reached=pull.get("changed_files") != len(listed),
        since=last if newer is not None else "",
        earlier=[c for c in comments if c],
    )


def _changed_file(listed: Mapping[str, Any]) -> ChangedFile:
    return ChangedFile(
        listed["filename"], listed.get("patch"), listed["status"], listed.get("changes", 0)
    )


def _changed_since(github: GitHubClient, last: str, head: str) -> dict[str, ChangedFile] | None:
    """The files changed after `last`, by path, or None when everything must be reviewed."""
    try:
        comparison = github.compare(last, head)
    except httpx.HTTPError:
        return None  # after a force push GitHub may no longer have the commit
    listed = comparison.get("files")
    is_ancestor = comparison["merge_base_commit"]["sha"] == last
    if listed is None or len(listed) >= MAX_COMPARED_FILES or not is_ancestor:
        return None
    return {f["filename"]: _changed_file(f) for f in listed}


def _only_new(file: ChangedFile, newer: ChangedFile) -> ChangedFile | None:
    """The file with only its new changes, or None if it has none.

    `file` holds everything the pull request changes in it, `newer` what the last commits changed.
    """
    if not is_supported(file):
        return file  # only counted
    if newer.patch and file.patch:
        patch = shared_changes(newer.patch, file.patch)
        return replace(file, patch=patch) if patch else None
    # GitHub left a diff out: review all of the file's changes, unless there is nothing new.
    return None if has_nothing_to_review(newer) else file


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


def _is_own(comment: Mapping[str, Any]) -> bool:
    """Whether this bot wrote it: anyone can copy the marker or the format into a comment."""
    user = comment.get("user") or {}
    return user.get("login") == "github-actions[bot]" and user.get("type") == "Bot"


def _find_status(github: GitHubClient, number: int, base: str) -> tuple[int | None, str]:
    """The ID of the bot's one status comment, if any, and the last commit fully reviewed against
    this base branch."""
    for comment in github.list_comments(number):
        body = comment.get("body") or ""
        if _is_own(comment) and body.startswith(MARKER):
            return comment["id"], last_reviewed(body, base)
    return None, ""


def run(
    env: Mapping[str, str],
    transport: httpx.BaseTransport | None,
    make_model: Callable[[str, str], ModelClient],
) -> Outcome:
    """Do the whole job."""
    event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    # Stripped because an HTTP library may quote a malformed header value in its error.
    api_key = env.get("REVIEWBOT_API_KEY", "").strip()
    allow_private = env.get("REVIEWBOT_ALLOW_PRIVATE_REPOS", "")
    reason = skip_reason(env.get("GITHUB_EVENT_NAME", ""), event, api_key, allow_private)
    if reason:
        return _skipped(reason)

    number = event["pull_request"]["number"]
    model = env["REVIEWBOT_MODEL"]
    github = GitHubClient(
        env["REVIEWBOT_GITHUB_TOKEN"].strip(),
        env["GITHUB_REPOSITORY"],
        env.get("GITHUB_API_URL", "https://api.github.com"),
        transport,
    )
    commit = base = ""
    try:
        # Read the head SHA now, next to the file list, so comments match the diff reviewed.
        pull = github.get_pull(number)
        # The event is a snapshot: a rerun can come long after the repository was made private.
        if _is_private(pull["base"]["repo"]) and allow_private != "true":
            return _skipped(PRIVATE)
        commit, base = pull["head"]["sha"], pull["base"]["ref"]
        _, last = _find_status(github, number, base)
        if last == commit:
            return _skipped(
                "this commit was already fully reviewed. "
                "To review it again, delete the bot's status comment and run this job again."
            )
        pr = _pull_request(github, number, pull, last)
        # Reading takes many requests, so look again right before any code is sent.
        pull = github.get_pull(number)
        if _is_private(pull["base"]["repo"]) and allow_private != "true":
            return _skipped(PRIVATE)
        if moved := _moved(pull, commit, base):
            return _skipped(moved)
        result = review(pr, make_model(api_key, model))
    except httpx.HTTPError as error:
        result = _unreadable(error)
    except Exception as error:
        result = _internal_error(error)

    if commit:
        try:
            if moved := _moved(github.get_pull(number), commit, base):
                return _skipped(moved)
        except httpx.HTTPError as error:
            result = _unreadable(error)

    note, rejected = "", False
    if result.findings:
        try:
            github.create_review(number, build_payload(result, commit))
        except httpx.HTTPError as error:
            note = f"GitHub did not accept the review ({_describe(error)}). The findings are below."
            rejected = True

    summary = render_summary(result, model, commit, note, rejected)
    try:
        # A review that is not complete keeps the old commit, so the next one covers its changes.
        comment_id, last = _find_status(github, number, base)
        if result.completed and not result.partial and not rejected:
            last = commit
        body = render_comment(result, model, commit, note, rejected, last, base)
        if comment_id is None:
            github.create_comment(number, body)
        else:
            github.update_comment(comment_id, body)
    except httpx.HTTPError as error:
        summary += f"\nThe status comment could not be written ({_describe(error)}).\n"
    return Outcome(summary, finished=result.completed)


def _skipped(reason: str) -> Outcome:
    return Outcome(f"## AI code review\n\nSkipped: {reason}\n", skipped=reason)


def _unreadable(error: httpx.HTTPError) -> ReviewResult:
    reason = f"could not read the pull request from GitHub ({_describe(error)})"
    return ReviewResult(completed=False, reason=reason)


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
