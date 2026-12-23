import json

import httpx
import pytest
from fakes import PATCH, FakeModel, finding

from reviewbot.__main__ import main, skip_reason

KEY = "sk-ant-secret-key"
TOKEN = "ghs_secret_token"


def event(**changes):
    pr = {
        "number": 7,
        "draft": False,
        "user": {"login": "kelvin"},
        "head": {"sha": "abc123", "repo": {"full_name": "o/r"}},
        "base": {"repo": {"full_name": "o/r"}},
    }
    return {"pull_request": pr | changes}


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
    assert expected in skip_reason("pull_request", event(**changes), key)


def test_a_normal_pull_request_is_not_skipped():
    assert skip_reason("pull_request", event(), KEY) is None


def test_other_events_are_skipped():
    assert skip_reason("pull_request_target", event(), KEY)
    assert skip_reason("pull_request", {}, KEY)


class Run:
    """Run main() against a fake GitHub and a fake model."""

    def __init__(self, tmp_path, model=None, event_data=None, key=KEY, status=200, files=None):
        self.posted: list[dict] = []
        self.requests: list[httpx.Request] = []
        self.status = status
        self.files = files or [{"filename": "app.py", "patch": PATCH, "status": "modified"}]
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
            "REVIEWBOT_MODEL": "claude-test",
        }
        self.built: list[tuple[str, str]] = []
        self.code = main(env, transport=httpx.MockTransport(self.handle), make_model=self.make)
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
    assert run.built == [(KEY, "claude-test")]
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
    run = Run(tmp_path, model=FakeModel(finding(), stop_reason="refusal"))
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
