"""Entry point for the Action: read the event, review the pull request, post the result."""

import json
import os
import sys
import traceback
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import anthropic
import httpx

from reviewbot.github import GitHubClient
from reviewbot.model import ClaudeModel
from reviewbot.post import build_payload, render_summary
from reviewbot.review import ChangedFile, ModelClient, PullRequest, ReviewResult, review


def skip_reason(event_name: str, event: Mapping[str, Any], api_key: str) -> str | None:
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
    if not api_key:
        return "no Anthropic API key was provided."
    return None


def make_claude(api_key: str, model: str) -> ModelClient:
    return ClaudeModel(anthropic.Anthropic(api_key=api_key), model)


def run(
    env: Mapping[str, str],
    transport: httpx.BaseTransport | None,
    make_model: Callable[[str, str], ModelClient],
) -> str:
    """Do the whole job and return the job summary."""
    event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    # Stripped because an HTTP library may quote a malformed header value in its error.
    api_key = env.get("REVIEWBOT_API_KEY", "").strip()
    if reason := skip_reason(env.get("GITHUB_EVENT_NAME", ""), event, api_key):
        return f"## AI code review\n\nSkipped: {reason}\n"

    number = event["pull_request"]["number"]
    github = GitHubClient(
        env["REVIEWBOT_GITHUB_TOKEN"].strip(),
        env["GITHUB_REPOSITORY"],
        env.get("GITHUB_API_URL", "https://api.github.com"),
        transport,
    )
    try:
        # Read the head SHA now, next to the file list, so comments match the diff reviewed.
        pull = github.get_pull(number)
        files = github.list_files(number)
    except httpx.HTTPError as error:
        reason = f"could not read the pull request from GitHub ({_describe(error)})"
        return render_summary(ReviewResult(completed=False, reason=reason))

    pr = PullRequest(
        title=pull["title"],
        body=pull["body"] or "",
        files=[
            ChangedFile(f["filename"], f.get("patch"), f["status"], f.get("changes", 0))
            for f in files
        ],
    )
    result = review(pr, make_model(api_key, env["REVIEWBOT_MODEL"]))
    if not result.findings:
        return render_summary(result)
    try:
        github.create_review(number, build_payload(result, pull["head"]["sha"]))
    except httpx.HTTPError as error:
        note = f"GitHub did not accept the review ({_describe(error)}). The findings are below."
        return render_summary(result, note=note, list_findings=True)
    return render_summary(result)


def _describe(error: httpx.HTTPError) -> str:
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    return type(error).__name__


def main(
    env: Mapping[str, str] = os.environ,
    *,
    transport: httpx.BaseTransport | None = None,
    make_model: Callable[[str, str], ModelClient] = make_claude,
) -> int:
    """Always returns 0, so a failed review never blocks a merge."""
    try:
        summary = run(env, transport, make_model)
    except Exception as error:
        # Frames only: an exception message could quote a request header.
        traceback.print_tb(error.__traceback__)
        reason = f"internal error ({type(error).__name__})"
        summary = render_summary(ReviewResult(completed=False, reason=reason))
    if "**The review did not finish:**" in summary:  # model text cannot forge the asterisks
        print("::warning::The AI code review did not finish. See the job summary.")
    if path := env.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as file:
            file.write(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
