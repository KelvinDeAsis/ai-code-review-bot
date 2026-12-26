import base64
import json

import httpx
import pytest
from fakes import PATCH, FakeModel, finding

from reviewbot.__main__ import MAX_CONTENT_FILES, main, skip_reason
from reviewbot.diff import parse_patch
from reviewbot.model import GeminiModel
from reviewbot.post import MARKER, last_reviewed, stored_commit
from reviewbot.review import ChangedFile

KEY = "AIza-secret-key"
TOKEN = "ghs_secret_token"
HEAD = "abc123def456" + "0" * 28
LAST = "1a2b3c4d5e6f" + "0" * 28


def stored(body, base="main"):
    return last_reviewed(body, base)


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
        self.changed_files = None  # None: as many as GitHub lists
        self.private = [False]  # what GitHub says at each read; the event can be older
        self.bases = ["main"]  # the base branch at each read; the last one stays
        self.comments: list[dict] = []
        self.comment_status = 201
        self.review_comments: list[dict] = []
        self.comparison = None  # None: GitHub does not know the commit
        self.heads = [HEAD]  # the head at each read of the pull request; the last one stays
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
        if "/compare/" in path:
            if isinstance(self.comparison, httpx.Response):
                return self.comparison
            found = self.comparison is not None
            return httpx.Response(200 if found else 404, json=self.comparison or {})
        if "/comments" in path:
            if request.method == "GET":
                page = int(request.url.params["page"])
                items = self.review_comments if path.startswith("/pulls/") else self.comments
                return httpx.Response(200, json=items[(page - 1) * 100 : page * 100])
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
        head = self.heads.pop(0) if len(self.heads) > 1 else self.heads[0]
        if isinstance(head, int):
            return httpx.Response(head, json={})
        base = self.bases.pop(0) if len(self.bases) > 1 else self.bases[0]
        private = self.private.pop(0) if len(self.private) > 1 else self.private[0]
        pull = {
            "title": "Add mean",
            "body": None,
            "head": {"sha": head},
            "base": {"ref": base, "repo": {"private": private}},
            "changed_files": self.changed_files or len(self.files),
        }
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
    assert payload["commit_id"] == HEAD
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


@pytest.mark.parametrize("private", [True, None])
def test_a_repository_made_private_after_the_event_is_not_read(tmp_path, private):
    run = Run(tmp_path, private=[private])
    assert (run.code, run.posted, run.written, run.built) == (0, [], [], [])
    assert "allow-private-repos" in run.summary
    assert not [r for r in run.requests if r.url.path.endswith("/files")]


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"private": [False, True]}, "allow-private-repos"),
        ({"heads": [HEAD, "f" * 40]}, "newer commit was pushed"),
        ({"bases": ["main", "release"]}, "base branch changed"),
    ],
)
def test_nothing_is_sent_when_something_changed_while_reading(tmp_path, change, expected):
    run = Run(tmp_path, **change)
    assert (run.code, run.posted, run.written, run.model.requests) == (0, [], [], [])
    assert run.requests[-1].url.path == "/repos/o/r/pulls/7"  # after the files, not before
    assert "/repos/o/r/git/blobs/b1" in [r.url.path for r in run.requests]
    assert expected in run.summary


def test_a_repository_made_private_is_reviewed_when_allowed(tmp_path):
    assert len(Run(tmp_path, private=[True], allow="true").posted) == 1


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
    assert run.fetched("trees") == [HEAD] and run.fetched("blobs") == ["b1"]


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


def test_a_file_github_did_not_list_makes_the_review_partial(tmp_path):
    run = Run(tmp_path, changed_files=2, model=FakeModel())
    [(_, _, body)] = run.written
    assert "Partly reviewed" in body and "No problems found" not in body
    assert "did not list every changed file" in body
    assert stored(body) == ""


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


# A second push: the pull request already had lines 1 to 3 of app.py, and the push adds 4 to 6.
TWO_PUSHES = PATCH.replace("+1,3", "+1,6") + (
    "\n+\n+def first(values):\n+    return values[0] if values else values[1]"
)
SECOND_PUSH = "@@ -2,2 +2,5 @@\n" + "\n".join(
    [" " + row[1:] for row in TWO_PUSHES.split("\n")[2:4]] + TWO_PUSHES.split("\n")[4:]
)
TWO_PUSHES_SOURCE = "\n".join(row[1:] for row in TWO_PUSHES.split("\n")[1:]) + "\n"
NEW_BUG = finding(line=6, title="Wrong index", evidence="values[1]")


def compared(*files, base=LAST):
    return {"merge_base_commit": {"sha": base}, "files": list(files)}


def reviewed_comment(sha=LAST, base="main", **changes):
    return bot_comment(555, body=f"{MARKER}\n{stored_commit(sha, base)}old", **changes)


def second_push(tmp_path, **changes):
    options = {
        "model": FakeModel(NEW_BUG),
        "files": [patched("app.py", patch=TWO_PUSHES)],
        "blobs": {"b1": TWO_PUSHES_SOURCE},
        "comments": [reviewed_comment()],
        "comparison": compared(patched("app.py", patch=SECOND_PUSH)),
    }
    return Run(tmp_path, **options | changes)


def patched_file(patch):
    return ChangedFile("app.py", patch)


def added_lines(file):
    return [line.number for line in parse_patch(file.patch) if line.marker == "+"]


def test_a_complete_review_stores_the_commit(tmp_path):
    assert stored(Run(tmp_path).written[0][2]) == HEAD


def test_a_second_push_reviews_only_the_new_lines(tmp_path):
    (tmp_path / "1").mkdir()
    (tmp_path / "2").mkdir()
    first = Run(tmp_path / "1", heads=[LAST])
    status = bot_comment(555, body=first.written[0][2])
    old_bug, new_bug = finding(line=1, evidence="def mean(values):"), NEW_BUG
    run = second_push(tmp_path / "2", comments=[status], model=FakeModel(old_bug, new_bug))
    assert [r.url.path for r in run.requests if "/compare/" in r.url.path] == [
        f"/repos/o/r/compare/{LAST}...{HEAD}"
    ]
    [file] = run.sent
    assert added_lines(file) == [4, 5, 6]
    assert file.content == TWO_PUSHES_SOURCE  # the functions around the change are still shown
    assert [c["line"] for c in run.posted[0]["comments"]] == [6]  # line 1 is outside the push
    [(method, _, body)] = run.written
    assert method == "PATCH" and stored(body) == HEAD
    assert "Possible problems found in the changes since `1a2b3c4`: 1." in body


def test_a_clean_second_push_does_not_make_older_comments_look_resolved(tmp_path):
    body = second_push(tmp_path, model=FakeModel()).written[0][2]
    assert "No problems found in the changes since `1a2b3c4`." in body
    assert "No problems found." not in body


def test_files_that_did_not_change_since_are_left_out(tmp_path):
    files = [patched("old.py"), patched("app.py", patch=TWO_PUSHES), patched("old.md")]
    run = second_push(tmp_path, files=files)
    assert [f.path for f in run.sent] == ["app.py"]
    assert "old.py" not in run.written[0][2] and "other types" not in run.written[0][2]


@pytest.mark.parametrize(
    "files",
    [
        [patched("README.md")],
        [],  # an empty commit
        [patched("elsewhere.py")],  # merged from the base branch
        [patched("app.py", patch="@@ -90,2 +90,3 @@\n a\n+b\n c")],  # the same, in this file
        [patched("app.py", patch=None, status="renamed", changes=0)],
    ],
)
def test_a_push_with_nothing_new_to_review_calls_no_model(tmp_path, files):
    run = second_push(tmp_path, comparison=compared(*files))
    assert run.model.requests == []
    body = run.written[0][2]
    assert "Nothing to review in the changes since `1a2b3c4`." in body
    assert stored(body) == HEAD


def test_a_file_whose_new_changes_github_left_out_is_reviewed_whole(tmp_path):
    big = patched("app.py", patch=None, changes=9000)
    run = second_push(tmp_path, comparison=compared(big))
    assert added_lines(run.sent[0]) == [2, 3, 4, 5, 6]


FULL_REVIEWS = {
    "force push": {"comparison": compared(patched("app.py", patch=SECOND_PUSH), base="f" * 40)},
    "commit is gone": {"comparison": None},
    "comparison fails": {"comparison": httpx.Response(500, json={})},
    "no file list": {"comparison": {"merge_base_commit": {"sha": LAST}}},
    "300 files": {
        "comparison": compared(
            patched("app.py", patch=SECOND_PUSH), *[patched(f"{i}.md") for i in range(299)]
        )
    },
    "no status comment": {"comments": []},
    "no marker": {"comments": [bot_comment(555)]},
    "someone else's marker": {"comments": [reviewed_comment(login="mallory", kind="User")]},
    "someone else's marker for the head": {
        "comments": [reviewed_comment(HEAD, login="mallory", kind="User")]
    },
    "another bot's marker": {"comments": [reviewed_comment(login="other[bot]")]},
    "marker lower down": {
        "comments": [bot_comment(555, body=f"{MARKER}\nold\n<!-- reviewed: {LAST} -->\n")]
    },
}


@pytest.mark.parametrize("changes", FULL_REVIEWS.values(), ids=FULL_REVIEWS)
def test_everything_is_reviewed_when_the_new_changes_cannot_be_told(tmp_path, changes):
    run = second_push(tmp_path, **changes)
    assert added_lines(run.sent[0]) == [2, 3, 4, 5, 6]
    body = run.written[0][2]
    assert "Possible problems found: 1." in body and "since" not in body
    assert "Partly reviewed" not in body
    assert stored(body) == HEAD


def test_299_compared_files_are_all_there_are(tmp_path):
    others = [patched(f"{i}.md") for i in range(298)]
    run = second_push(tmp_path, comparison=compared(patched("app.py", patch=SECOND_PUSH), *others))
    assert added_lines(run.sent[0]) == [4, 5, 6]


def test_a_commit_that_was_fully_reviewed_is_skipped(tmp_path, capsys):
    run = Run(tmp_path, comments=[reviewed_comment(HEAD)])
    assert (run.code, run.posted, run.written, run.built) == (0, [], [], [])
    assert "already fully reviewed" in run.summary
    assert capsys.readouterr().out.startswith("::notice::Skipped: this commit was already")


def test_the_same_commit_is_reviewed_again_after_the_base_branch_changes(tmp_path):
    run = Run(tmp_path, comments=[reviewed_comment(HEAD, base="release")])
    [(_, _, body)] = run.written
    assert len(run.posted) == 1
    assert stored(body) == HEAD and stored(body, "release") == ""


def test_a_second_push_after_the_base_branch_changed_is_a_full_review(tmp_path):
    run = second_push(tmp_path, comments=[reviewed_comment(base="release")])
    assert not [r for r in run.requests if "/compare/" in r.url.path]
    assert added_lines(run.sent[0]) == added_lines(patched_file(TWO_PUSHES))


def test_a_base_branch_changed_during_the_review_posts_nothing(tmp_path):
    run = Run(tmp_path, bases=["main", "main", "release"])
    assert (run.code, run.posted, run.written) == (0, [], [])
    assert "base branch changed" in run.summary


OVERLOADED = httpx.Response(500, json={"error": {"code": "api_error", "message": "m"}})
NOT_COMPLETE = {
    "api error": ({"make": gemini(lambda request: OVERLOADED)}, "did not finish"),
    "cut off": ({"model": FakeModel(status="incomplete")}, "did not finish"),
    "crash": ({"model": FakeModel(error=RuntimeError("x"))}, "did not finish"),
    "partial": (
        {
            "files": [patched("app.py", patch=TWO_PUSHES), patched("big.py", patch=None)],
            "comparison": compared(patched("app.py", patch=SECOND_PUSH), patched("big.py")),
        },
        "Partly reviewed",
    ),
    "rejected review": ({"status": 422}, "did not accept the review"),
}


@pytest.mark.parametrize(("changes", "expected"), NOT_COMPLETE.values(), ids=NOT_COMPLETE)
def test_a_review_that_is_not_complete_keeps_the_old_commit(tmp_path, changes, expected):
    run = second_push(tmp_path, **changes)
    assert run.code == 0
    [(method, path, body)] = run.written
    assert (method, path) == ("PATCH", "/issues/comments/555")
    assert expected in body and expected in run.summary
    assert "No problems found" not in body
    assert stored(body) == LAST


@pytest.mark.parametrize(("changes", "expected"), NOT_COMPLETE.values(), ids=NOT_COMPLETE)
def test_a_first_review_that_is_not_complete_stores_no_commit(tmp_path, changes, expected):
    [(method, _, body)] = second_push(tmp_path, comments=[], **changes).written
    assert method == "POST" and expected in body
    assert stored(body) == "" and "<!-- reviewed" not in body


def test_findings_of_a_rejected_review_come_back_on_the_next_run(tmp_path):
    (tmp_path / "1").mkdir()
    (tmp_path / "2").mkdir()
    rejected = second_push(tmp_path / "1", status=422)
    assert "Wrong index" in rejected.written[0][2]
    status = bot_comment(555, body=rejected.written[0][2])
    again = second_push(tmp_path / "2", comments=[status])
    assert [c["line"] for c in again.posted[0]["comments"]] == [6]


@pytest.mark.parametrize(
    "model", [FakeModel(finding()), FakeModel(), FakeModel(status="incomplete")]
)
def test_a_moved_head_posts_nothing(tmp_path, capsys, model):
    run = Run(tmp_path, model=model, heads=[HEAD, HEAD, "f" * 40], comments=[reviewed_comment()])
    assert (run.code, run.posted, run.written) == (0, [], [])
    assert len(run.model.requests) == 1
    assert "newer commit was pushed" in run.summary
    assert "problems found" not in run.summary
    assert "::warning::" not in capsys.readouterr().out


def test_nothing_is_posted_when_the_head_cannot_be_read_again(tmp_path):
    run = Run(tmp_path, heads=[HEAD, HEAD, 502], comments=[reviewed_comment()])
    assert run.posted == []
    [(_, _, body)] = run.written
    assert "did not finish" in body and "HTTP 502" in body
    assert stored(body) == LAST


def posted_comments(run, **changes):
    """What GitHub lists after a run: the comments of its review."""
    user = {"login": "github-actions[bot]", "type": "Bot"}
    [payload] = run.posted
    return [{"user": user} | c | changes for c in payload["comments"]]


def after_a_force_push(tmp_path, model, **changes):
    (tmp_path / "1").mkdir()
    (tmp_path / "2").mkdir()
    earlier = posted_comments(Run(tmp_path / "1"), **changes)
    return Run(tmp_path / "2", model=model, review_comments=earlier)


def test_a_repeated_finding_is_counted_and_not_posted(tmp_path):
    model = FakeModel(finding(title="Same thing again"), verdicts=("duplicate",))
    run = after_a_force_push(tmp_path, model)
    [[text]] = run.model.repeats.values()
    assert "Empty list crashes" in text
    assert run.posted == []
    body = run.written[0][2]
    assert "No new problems found." in body
    assert "Not repeated: 1 already in an earlier comment." in body
    assert stored(body) == HEAD


def test_a_different_bug_on_the_same_line_is_posted(tmp_path):
    other = finding(title="Strings crash", failure='mean("ab") raises TypeError.')
    run = after_a_force_push(tmp_path, FakeModel(other, finding(), verdicts=("keep", "duplicate")))
    assert list(run.model.repeats) == [1, 2]
    [comment] = run.posted[0]["comments"]
    assert comment["line"] == 3 and "Strings crash" in comment["body"]


@pytest.mark.parametrize(
    "changes",
    [
        {"user": {"login": "mallory", "type": "User"}},
        {"user": None},
        {"body": None},
        {"body": "**Medium bug: looks right** but is something else"},
    ],
)
def test_other_comments_are_never_taken_for_repeats(tmp_path, changes):
    run = after_a_force_push(tmp_path, FakeModel(finding(), verdicts=("duplicate",)), **changes)
    assert not run.model.repeats
    assert len(run.posted) == 1
