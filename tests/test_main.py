import json

import httpx
import pytest
from fakes import PATCH, FakeModel, finding

from reviewbot.__main__ import main, skip_reason
from reviewbot.model import GeminiModel

KEY = "AIza-secret-key"
TOKEN = "ghs_secret_token"


def event(**changes):
    pr = {
        "number": 7,
        "draft": False,
        "user": {"login": "kelvin"},
        "head": {"sha": "abc123", "repo": {"full_name": "o/r"}},
        "base": {"repo": {"full_name": "o/r"}},
    }
    return {"pull_request": pr | changes, "repository": {"private": False}}


FORK = {"sha": "abc123", "repo": {"full_name": "someone/r"}}
DELETED_FORK = {"sha": "abc123", "repo": None}
DEPENDABOT = {"login": "dependabot[bot]"}


@pytest.mark.parametrize(
    ("changes", "key", "expected"),
    [
        ({"draft": True}, KEY, "draft"),
        ({"head": FORK}, KEY, "fork"),
        ({"head": FORK}, "", "fork"),
        ({"head": DELETED_FORK}, KEY, "fork"),
        ({"user": DEPENDABOT}, KEY, "Dependabot"),
        ({"user": DEPENDABOT}, "", "Dependabot"),
        ({}, "", "API key"),
    ],
)
def test_skip_rules(changes, key, expected):
    assert expected in skip_reason("pull_request", event(**changes), key, "false")


def test_a_normal_pull_request_is_not_skipped():
    assert skip_reason("pull_request", event(), KEY, "false") is None


def test_other_events_are_skipped():
    assert skip_reason("pull_request_target", event(), KEY, "false")
    assert skip_reason("pull_request", {}, KEY, "false")


def private_event(repository, **changes):
    return event(**changes) | {"repository": repository}


PRIVATE = {"private": True}


@pytest.mark.parametrize("repository", [PRIVATE, {}, None, {"private": None}])
@pytest.mark.parametrize("allow", ["false", "", "True", " true", "yes"])
def test_private_or_unknown_repositories_need_the_setting(repository, allow):
    reason = skip_reason("pull_request", private_event(repository), KEY, allow)
    assert "allow-private-repos" in reason and "Google" in reason


@pytest.mark.parametrize("repository", [PRIVATE, {}])
def test_private_repositories_are_reviewed_when_allowed(repository):
    assert skip_reason("pull_request", private_event(repository), KEY, "true") is None


def test_private_rule_order():
    assert "fork" in skip_reason("pull_request", private_event(PRIVATE, head=FORK), KEY, "false")
    bot = private_event(PRIVATE, user=DEPENDABOT)
    assert "Dependabot" in skip_reason("pull_request", bot, KEY, "false")
    assert "allow-private" in skip_reason("pull_request", private_event(PRIVATE), "", "false")


class Run:
    """Run main() against a fake GitHub and a fake model."""

    def __init__(
        self, tmp_path, model=None, event_data=None, key=KEY, status=200, allow="false", make=None
    ):
        self.posted: list[dict] = []
        self.requests: list[httpx.Request] = []
        self.status = status
        self.files = [{"filename": "app.py", "patch": PATCH, "status": "modified"}]
        self.model = model or FakeModel(finding())
        event_path = tmp_path / "event.json"
        event_path.write_text(json.dumps(event_data or event()), encoding="utf-8")
        summary = tmp_path / "summary.md"
        env = {
            "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_EVENT_PATH": str(event_path),
            "GITHUB_REPOSITORY": "o/r",
            "GITHUB_STEP_SUMMARY": str(summary),
            "REVIEWBOT_API_KEY": key,
            "REVIEWBOT_GITHUB_TOKEN": TOKEN + "\n",
            "REVIEWBOT_MODEL": "gemini-test",
            "REVIEWBOT_ALLOW_PRIVATE_REPOS": allow,
        }
        self.built: list[tuple[str, str]] = []
        self.code = main(
            env, transport=httpx.MockTransport(self.handle), make_model=make or self.make
        )
        self.summary = summary.read_text(encoding="utf-8")

    def make(self, key, model):
        self.built.append((key, model))
        return self.model

    def handle(self, request):
        self.requests.append(request)
        if request.method == "POST":
            self.posted.append(json.loads(request.content))
            return httpx.Response(self.status, json={})
        if request.url.path.endswith("/files"):
            return httpx.Response(200, json=self.files)
        return httpx.Response(
            200, json={"title": "Add mean", "body": None, "head": {"sha": "abc123"}}
        )


def test_end_to_end_posts_one_review(tmp_path):
    run = Run(tmp_path)
    assert run.code == 0
    assert run.built == [(KEY, "gemini-test")]
    [payload] = run.posted
    assert payload["commit_id"] == "abc123"
    assert payload["event"] == "COMMENT"
    assert [(c["path"], c["line"], c["side"]) for c in payload["comments"]] == [
        ("app.py", 3, "RIGHT")
    ]
    assert "Possible problems found: 1" in run.summary


def test_zero_findings_posts_nothing(tmp_path):
    run = Run(tmp_path, model=FakeModel())
    assert run.posted == []
    assert "No problems found" in run.summary


def test_unfinished_review_posts_nothing_and_exits_zero(tmp_path):
    run = Run(tmp_path, model=FakeModel(finding(), status="incomplete"))
    assert (run.code, run.posted) == (0, [])
    assert "did not finish" in run.summary
    assert "No problems found" not in run.summary


def test_rejected_review_puts_findings_in_the_summary(tmp_path):
    run = Run(tmp_path, status=422)
    assert run.code == 0
    assert "422" in run.summary and "app.py:3" in run.summary
    assert "ZeroDivisionError" in run.summary


def test_skipped_run_calls_nothing(tmp_path):
    run = Run(tmp_path, event_data=event(head=FORK))
    assert (run.code, run.requests, run.built) == (0, [], [])
    assert "fork" in run.summary


def test_github_read_failure_is_not_finished(tmp_path, monkeypatch):
    monkeypatch.setattr(Run, "handle", lambda self, request: httpx.Response(403, json={}))
    run = Run(tmp_path)
    assert run.code == 0
    assert "did not finish" in run.summary and "403" in run.summary


def test_unexpected_errors_are_reported_without_secrets(tmp_path, capsys):
    run = Run(tmp_path, model=FakeModel(error=RuntimeError(f"boom {KEY} {TOKEN}")))
    output = capsys.readouterr()
    assert run.code == 0
    assert "did not finish" in run.summary
    for secret in (KEY, TOKEN):
        assert secret not in run.summary + output.out + output.err


def test_private_repository_calls_nothing(tmp_path):
    run = Run(tmp_path, event_data=private_event(PRIVATE))
    assert (run.code, run.requests, run.built) == (0, [], [])
    assert "allow-private-repos" in run.summary


def test_allowed_private_repository_is_reviewed(tmp_path):
    run = Run(tmp_path, event_data=private_event(PRIVATE), allow="true")
    assert len(run.posted) == 1


def test_skips_are_printed_as_notices(tmp_path, capsys):
    Run(tmp_path, event_data=event(draft=True))
    assert capsys.readouterr().out == "::notice::Skipped: the pull request is a draft.\n"


@pytest.mark.parametrize(("status", "warned"), [("completed", False), ("incomplete", True)])
def test_warning_only_when_not_finished(tmp_path, capsys, status, warned):
    Run(tmp_path, model=FakeModel(finding(), status=status))
    assert ("::warning::" in capsys.readouterr().out) is warned


def gemini(handler):
    return lambda key, model: GeminiModel(key, model, transport=httpx.MockTransport(handler))


def test_end_to_end_through_gemini(tmp_path):
    reply = {
        "status": "completed",
        "steps": [
            {
                "type": "model_output",
                "content": [{"type": "text", "text": json.dumps({"findings": [finding()]})}],
            }
        ],
        "usage": {"total_input_tokens": 9, "total_output_tokens": 4, "total_thought_tokens": 2},
    }
    run = Run(tmp_path, make=gemini(lambda request: httpx.Response(200, json=reply)))
    assert [c["line"] for c in run.posted[0]["comments"]] == [3]
    assert "Tokens: 9 in, 4 out, 2 thinking." in run.summary


@pytest.mark.parametrize("key", ["bad\nsecretpart", "secretpart\u00e9"])
def test_malformed_key_never_appears_in_output(tmp_path, capsys, key):
    run = Run(tmp_path, key=key, make=gemini(lambda request: httpx.Response(200, json={})))
    output = capsys.readouterr()
    assert "did not finish" in run.summary
    assert "secretpart" not in run.summary + output.out + output.err
