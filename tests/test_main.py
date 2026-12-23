import base64
import json

import httpx
import pytest
from fakes import PATCH, FakeModel, finding

from reviewbot.__main__ import MAX_CONTENT_FILES, main, skip_reason
from reviewbot.model import GeminiModel
from reviewbot.post import MARKER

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


SOURCE = "def mean(values):\n    total = sum(values)\n    return total / len(values)\n"


class Run:
    """Run main() against a fake GitHub and a fake model."""

    def __init__(
        self,
        tmp_path,
        model=None,
        event_data=None,
        key=KEY,
        status=200,
        allow="false",
        make=None,
        **github,
    ):
        self.posted: list[dict] = []
        self.requests: list[httpx.Request] = []
        self.status = status
        self.files = [{"filename": "app.py", "patch": PATCH, "status": "modified"}]
        self.tree = [{"path": "app.py", "mode": "100644", "sha": "b1", "size": 90}]
        self.truncated = False
        self.tree_status = 200
        self.blobs = {"b1": SOURCE}
        self.changed_files = None
        self.comments: list[dict] = []
        self.comment_status = 201
        self.written: list[tuple[str, str, str]] = []  # method, path, body
        for name, value in github.items():
            setattr(self, name, value)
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
        path = request.url.path.removeprefix("/repos/o/r")
        if "/comments" in path:
            if request.method == "GET":
                page = int(request.url.params["page"])
                return httpx.Response(200, json=self.comments[(page - 1) * 100 : page * 100])
            body = json.loads(request.content)["body"]
            self.written.append((request.method, path, body))
            return httpx.Response(self.comment_status, json={})
        if request.method == "POST":
            self.posted.append(json.loads(request.content))
            return httpx.Response(self.status, json={})
        if path.startswith("/git/trees/"):
            tree = {"tree": self.tree, "truncated": self.truncated}
            return httpx.Response(self.tree_status, json=tree)
        if path.startswith("/git/blobs/"):
            data = self.blobs[path.rsplit("/", 1)[1]]
            data = data.encode() if isinstance(data, str) else data
            content = base64.b64encode(data).decode()
            return httpx.Response(200, json={"content": content, "encoding": "base64"})
        if path.endswith("/files"):
            page = int(request.url.params["page"])
            return httpx.Response(200, json=self.files[(page - 1) * 100 : page * 100])
        pull = {"title": "Add mean", "body": None, "head": {"sha": "abc123def456"}}
        if self.changed_files is not None:
            pull["changed_files"] = self.changed_files
        return httpx.Response(200, json=pull)

    def fetched(self, kind):
        return [
            r.url.path.rsplit("/", 1)[1] for r in self.requests if f"/git/{kind}/" in r.url.path
        ]

    @property
    def sent(self):
        return self.model.requests[0].files


def test_end_to_end_posts_one_review(tmp_path):
    run = Run(tmp_path)
    assert run.code == 0
    assert run.built == [(KEY, "gemini-test")]
    [payload] = run.posted
    assert payload["commit_id"] == "abc123def456"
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
    def handle(self, request):
        if "/comments" in request.url.path:
            return httpx.Response(200, json=[])
        return httpx.Response(403, json={})

    monkeypatch.setattr(Run, "handle", handle)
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


def gemini_reply(data, tokens=(9, 4, 2)):
    step = {"type": "model_output", "content": [{"type": "text", "text": json.dumps(data)}]}
    usage = dict(
        zip(
            ("total_input_tokens", "total_output_tokens", "total_thought_tokens"),
            tokens,
            strict=True,
        )
    )
    return httpx.Response(200, json={"status": "completed", "steps": [step], "usage": usage})


def two_calls(*replies):
    queue = list(replies)
    return gemini(lambda request: queue.pop(0))


def verdict(number, value):
    return {"id": number, "verdict": value, "reason": "SECRET-REASON @octocat"}


def test_end_to_end_through_gemini(tmp_path, capsys):
    findings = {"findings": [finding(title="kept"), finding(title="gone")]}
    checked = {"verdicts": [verdict(1, "keep"), verdict(2, "drop")]}
    run = Run(tmp_path, make=two_calls(gemini_reply(findings), gemini_reply(checked, (5, 1, 1))))
    [comment] = run.posted[0]["comments"]
    assert "kept" in comment["body"]
    assert "Tokens: 14 in, 5 out, 3 thinking." in run.summary
    assert "Dropped: 1 by the second check." in run.summary
    output = capsys.readouterr()
    everything = [run.summary, output.out, output.err, json.dumps(run.posted), run.written[0][2]]
    assert not any("SECRET-REASON" in text or "gone" in text for text in everything)


@pytest.mark.parametrize(
    "second",
    [
        httpx.Response(429, json={"error": {"code": "quota_exceeded", "message": "m"}}),
        gemini_reply({"verdicts": [{"id": 7, "verdict": "keep", "reason": "SECRET-REASON"}]}),
    ],
)
def test_end_to_end_with_a_failed_check(tmp_path, capsys, second):
    run = Run(tmp_path, make=two_calls(gemini_reply({"findings": [finding()]}), second))
    assert run.posted == []
    body = run.written[0][2]
    for text in (run.summary, body):
        assert "could not be double-checked" in text
        assert "No problems found" not in text and "ZeroDivisionError" not in text
        assert "SECRET-REASON" not in text
    assert "::warning::" in capsys.readouterr().out


@pytest.mark.parametrize("key", ["bad\nsecretpart", "secretpart\u00e9"])
def test_malformed_key_never_appears_in_output(tmp_path, capsys, key):
    run = Run(tmp_path, key=key, make=gemini(lambda request: httpx.Response(200, json={})))
    output = capsys.readouterr()
    assert "did not finish" in run.summary
    assert "secretpart" not in run.summary + output.out + output.err


def bot_comment(comment_id, body=f"{MARKER}\nold", login="github-actions[bot]", kind="Bot"):
    return {"id": comment_id, "body": body, "user": {"login": login, "type": kind}}


def test_a_status_comment_is_created(tmp_path):
    run = Run(tmp_path)
    [(method, path, body)] = run.written
    assert (method, path) == ("POST", "/issues/7/comments")
    assert body.startswith(MARKER)
    assert "Possible problems found: 1" in body
    assert "Model: gemini-test" in body and "Commit: abc123d" in body


def test_the_status_comment_is_updated_in_place(tmp_path):
    others = [bot_comment(i, body="hello") for i in range(100)]
    run = Run(tmp_path, comments=[*others, bot_comment(555)], comment_status=200)
    [(method, path, _)] = run.written
    assert (method, path) == ("PATCH", "/issues/comments/555")


@pytest.mark.parametrize(
    "other",
    [
        bot_comment(1, login="mallory", kind="User"),
        bot_comment(1, login="github-actions[bot]", kind="User"),
        bot_comment(1, login="other[bot]"),
        bot_comment(1, body=f"quoted\n{MARKER}"),
        bot_comment(1, body=None),
    ],
)
def test_nobody_elses_comment_is_edited(tmp_path, other):
    [(method, _, _)] = Run(tmp_path, comments=[other]).written
    assert method == "POST"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"model": FakeModel()}, "No problems found"),
        ({"model": FakeModel(status="incomplete")}, "did not finish"),
        ({"model": FakeModel(error=RuntimeError("x"))}, "did not finish"),
    ],
)
def test_the_status_comment_covers_clean_and_unfinished_runs(tmp_path, changes, expected):
    [(_, _, body)] = Run(tmp_path, **changes).written
    assert expected in body


@pytest.mark.parametrize(
    "event_data", [event(head=FORK), private_event(PRIVATE), event(draft=True)]
)
def test_skipped_runs_get_no_comment(tmp_path, event_data):
    assert Run(tmp_path, event_data=event_data).requests == []


def test_a_rejected_status_comment_leaves_the_job_summary(tmp_path):
    run = Run(tmp_path, comment_status=403)
    assert run.code == 0 and len(run.posted) == 1
    assert "Possible problems found: 1" in run.summary
    assert "status comment could not be written (HTTP 403)" in run.summary


def test_rejected_review_puts_findings_in_the_status_comment(tmp_path):
    [(_, _, body)] = Run(tmp_path, status=422).written
    assert "ZeroDivisionError" in body and "app.py:3" in body


def test_the_model_gets_file_content_for_context(tmp_path):
    run = Run(tmp_path)
    assert run.sent[0].content == SOURCE
    assert run.fetched("trees") == ["abc123def456"] and run.fetched("blobs") == ["b1"]


def patched(name, **changes):
    return {"filename": name, "patch": PATCH, "status": "modified"} | changes


def entry(path, mode="100644", sha="b1", size=90):
    return {"path": path, "mode": mode, "sha": sha, "size": size}


def test_blobs_are_fetched_only_for_files_that_will_be_reviewed(tmp_path):
    names = ["app.py", "dist/a.js", "link.py", "sub.py", "README.md", "nodiff.py"]
    files = [patched(n) for n in names[:-1]] + [patched("nodiff.py", patch=None, changes=5)]
    tree = [entry(n, sha=f"s{i}") for i, n in enumerate(names)]
    tree[2]["mode"], tree[3]["mode"] = "120000", "160000"
    run = Run(tmp_path, files=files, tree=tree, blobs={"s0": SOURCE})
    assert run.fetched("blobs") == ["s0"]
    assert [f.path for f in run.sent] == ["app.py"]
    [(_, _, body)] = run.written
    assert "link.py: symbolic link" in body and "sub.py: submodule" in body
    assert "Partly reviewed" in body and "nodiff.py: GitHub sent no diff" in body


@pytest.mark.parametrize(
    "github",
    [
        {"truncated": True, "tree": []},
        {"tree_status": 500},
        {"tree": [entry("app.py", size=2_000_000)]},
        {"blobs": {"b1": b"\xff\xfe"}},
    ],
)
def test_without_usable_content_the_diff_is_reviewed_alone(tmp_path, github):
    run = Run(tmp_path, **github)
    assert run.sent[0].content is None
    assert len(run.posted) == 1


def test_content_is_fetched_for_a_limited_number_of_files(tmp_path):
    names = [f"m{i}.py" for i in range(MAX_CONTENT_FILES + 5)]
    run = Run(tmp_path, files=[patched(n) for n in names], tree=[entry(n) for n in names])
    assert len(run.fetched("blobs")) == MAX_CONTENT_FILES
    assert [f.path for f in run.sent] == names  # the rest are still reviewed, from their diffs
    assert run.sent[-1].content is None


def test_no_tree_call_without_supported_files(tmp_path):
    run = Run(tmp_path, files=[patched("README.md")])
    assert run.fetched("trees") == []


@pytest.mark.parametrize(("changed_files", "partial"), [(3000, False), (3001, True)])
def test_the_github_file_limit(tmp_path, changed_files, partial):
    files = [patched(f"{i}.md") for i in range(3000)]
    run = Run(tmp_path, files=files, changed_files=changed_files, model=FakeModel())
    [(_, _, body)] = run.written
    assert ("Partly reviewed" in body) is partial


def test_end_to_end_with_context_and_counting(tmp_path):
    def google(request):
        if request.url.path.endswith(":countTokens"):
            return httpx.Response(200, json={"totalTokens": 100})
        assert "       | def mean(values):" in json.loads(request.content)["input"]
        text = json.dumps({"findings": []})
        step = {"type": "model_output", "content": [{"type": "text", "text": text}]}
        return httpx.Response(200, json={"status": "completed", "steps": [step]})

    patch = "@@ -3 +3 @@\n-    return total\n+    return total / len(values)"
    run = Run(tmp_path, make=gemini(google), files=[patched("app.py", patch=patch)])
    assert "No problems found" in run.written[0][2]
