import pytest
from fakes import PATCH, FakeModel, finding, pull_request, verdicts_text

from reviewbot.model import ModelError
from reviewbot.review import MAX_REPEATS, ChangedFile, EarlierComment, review


def test_completed_review_returns_findings_and_usage():
    result = review(pull_request(), FakeModel(finding()))
    assert result.completed
    assert [f.line for f in result.findings] == [3]
    assert (result.input_tokens, result.output_tokens, result.thinking_tokens) == (110, 22, 33)


def test_findings_off_the_diff_are_dropped_and_counted():
    model = FakeModel(finding(), finding(line=99), finding(path="other.py"))
    result = review(pull_request(), model)
    assert len(result.findings) == 1
    assert result.off_diff == 2


def test_only_supported_extensions_reach_the_model():
    names = ["a.py", "b.js", "c.jsx", "d.ts", "e.tsx", "README.md", "f.pyc", "uv.lock"]
    model = FakeModel()
    review(pull_request(*[ChangedFile(name, PATCH) for name in names]), model)
    assert [f.path for f in model.requests[0].files] == names[:5]


def test_no_supported_files_makes_no_model_call():
    model = FakeModel()
    result = review(pull_request(ChangedFile("README.md", PATCH)), model)
    assert result.completed and result.reviewed == []
    assert model.requests == []


def test_a_supported_file_without_a_patch_is_reported_as_unreviewed():
    files = [
        ChangedFile("app.py", PATCH),
        ChangedFile("huge.py", None, status="modified", changes=9000),
        ChangedFile("gone.py", None, status="removed", changes=4),
        ChangedFile("moved.py", None, status="renamed", changes=0),
        ChangedFile("__init__.py", None, status="added", changes=0),
    ]
    result = review(pull_request(*files), FakeModel())
    assert result.unreviewed == [("huge.py", "GitHub sent no diff")]
    assert result.reviewed == ["app.py"] and result.partial


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("incomplete", "cut off at the output limit"),
        ("failed", "failed"),
        ("cancelled", "cancelled"),
        ("requires_action", "requires_action"),
        ("in_progress", "in_progress"),
        ("requires_continuation", "requires_continuation"),
        ("something_new", "something_new"),
    ],
)
def test_only_completed_is_usable(status, expected):
    # The text is valid, so only the status can reject it.
    result = review(pull_request(), FakeModel(finding(), status=status))
    assert not result.completed
    assert result.findings == []
    assert expected in result.reason
    assert result.output_tokens == 20


@pytest.mark.parametrize("text", ["", "  \n"])
def test_an_empty_reply_is_not_finished(text):
    result = review(pull_request(), FakeModel(text=text))
    assert not result.completed and "empty" in result.reason


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        '{"findings": [{"path": "app.py"}]}',
        '{"findings": [], "extra": 1}',
        "[]",
    ],
)
def test_invalid_output_is_not_finished(text):
    result = review(pull_request(), FakeModel(text=text))
    assert not result.completed and "not valid" in result.reason


@pytest.mark.parametrize(
    "changes", [{"category": "style"}, {"severity": "critical"}, {"line": "3"}, {"title": ""}]
)
def test_invalid_field_values_are_not_finished(changes):
    assert not review(pull_request(), FakeModel(finding(**changes))).completed


def test_a_model_error_is_not_finished_and_says_why():
    result = review(pull_request(), FakeModel(error=ModelError("the daily limit is used up")))
    assert not result.completed
    assert result.reason == "the daily limit is used up"


def test_skipped_and_unsupported_files_are_recorded_and_are_not_partial():
    files = [
        ChangedFile("app.py", PATCH),
        ChangedFile("dist/out.js", PATCH),
        ChangedFile("link.py", PATCH, mode="120000"),
        ChangedFile("generated/big.py", None, changes=9000),
        ChangedFile("README.md", PATCH),
        ChangedFile("logo.png", None, changes=0),
    ]
    model = FakeModel()
    result = review(pull_request(*files), model)
    assert [f.path for f in model.requests[0].files] == ["app.py"]
    assert [path for path, _ in result.skipped] == ["dist/out.js", "link.py", "generated/big.py"]
    assert result.other_files == 2
    assert not result.partial


def test_file_content_marked_generated_is_still_reviewed():
    patch = "@@ -0,0 +1 @@\n+# Code generated. DO NOT EDIT."
    model = FakeModel()
    review(pull_request(ChangedFile("a.py", patch)), model)
    assert len(model.requests) == 1


def test_the_file_limit_makes_a_review_partial():
    pr = pull_request()
    pr.file_limit_reached = True
    assert review(pr, FakeModel()).partial


@pytest.mark.parametrize(
    "changes",
    [{"failure": ""}, {"failure": " \n "}, {"evidence": ""}, {"evidence": "made_up()"}],
)
def test_unsupported_findings_are_dropped_and_not_checked(changes):
    model = FakeModel(finding(**changes))
    result = review(pull_request(), model)
    assert result.completed and result.findings == []
    assert (result.no_evidence, result.off_diff) == (1, 0)
    assert model.checks == []
    assert (result.input_tokens, result.output_tokens) == (100, 20)


def test_evidence_must_come_from_the_findings_own_file():
    other = ChangedFile("b.py", "@@ -0,0 +1 @@\n+only_in_b()")
    model = FakeModel(finding(evidence="only_in_b()"))
    result = review(pull_request(ChangedFile("app.py", PATCH), other), model)
    assert result.no_evidence == 1


def test_evidence_from_the_full_file_counts():
    content = "def mean(values):\n    total = sum(values)\n    return total / len(values)\nN = 1\n"
    file = ChangedFile("app.py", PATCH, content=content)
    assert review(pull_request(file), FakeModel(finding(evidence="N = 1"))).findings


def test_no_findings_means_no_second_call():
    model = FakeModel()
    review(pull_request(), model)
    assert model.checks == []


def test_only_files_with_findings_are_checked():
    files = [ChangedFile(name, PATCH) for name in ("app.py", "b.py", "c.py")]
    model = FakeModel(finding(path="c.py"), finding())
    review(pull_request(*files), model)
    [(pr, findings)] = model.checks
    assert [f.path for f in pr.files] == ["app.py", "c.py"]
    assert [f.path for f in findings] == ["c.py", "app.py"]
    assert pr.files[0] == model.requests[0].files[0]  # sent exactly as in the first call


def test_kept_findings_stay_in_order_and_rejected_ones_keep_their_reason():
    titles = ["one", "two", "three", "four"]
    model = FakeModel(
        *[finding(title=t) for t in titles],
        check_text=verdicts_text("keep", "drop", "keep", "drop", ids=(3, 2, 1, 4)),
    )
    result = review(pull_request(), model)
    assert [f.title for f in result.findings] == ["one", "three"]
    assert [f.title for f in result.before_check] == titles
    assert [(f.title, reason) for f, reason in result.rejected] == [
        ("two", "SECRET-REASON-2"),
        ("four", "SECRET-REASON-4"),
    ]


BROKEN_CHECKS = {
    "api error": {"check_error": ModelError("the daily limit is used up")},
    "cut off": {"check_status": "incomplete"},
    "failed": {"check_status": "failed"},
    "empty": {"check_text": " "},
    "not json": {"check_text": "keep them"},
    "extra field": {"check_text": '{"verdicts": [], "note": 1}'},
    "bad verdict": {"check_text": verdicts_text("maybe", "keep")},
    "string id": {
        "check_text": '{"verdicts": [{"id": "1", "verdict": "keep", "reason": ""}, '
        '{"id": 2, "verdict": "keep", "reason": ""}]}'
    },
    "missing id": {"check_text": verdicts_text("keep")},
    "repeated id": {"check_text": verdicts_text("keep", "drop", "keep", ids=(1, 1, 2))},
    "unknown id": {"check_text": verdicts_text("keep", "keep", "keep")},
    "id zero": {"check_text": verdicts_text("keep", "keep", ids=(0, 1))},
}


@pytest.mark.parametrize("broken", BROKEN_CHECKS.values(), ids=BROKEN_CHECKS)
def test_a_failed_check_posts_nothing(broken):
    result = review(pull_request(), FakeModel(finding(), finding(line=2, evidence="sum"), **broken))
    assert not result.completed
    assert result.findings == [] and result.rejected == []
    assert len(result.before_check) == 2
    assert result.reason.startswith(
        "2 possible problems were found but could not be double-checked"
    )
    assert result.input_tokens == (100 if "check_error" in broken else 110)


def test_one_unchecked_finding_is_worded_in_the_singular():
    result = review(pull_request(), FakeModel(finding(), check_status="incomplete"))
    assert result.reason == (
        "1 possible problem was found but could not be double-checked: "
        "the reply was cut off at the output limit"
    )


def earlier(text="the earlier comment", **changes):
    fields = {"path": "app.py", "category": "bug", "evidence": "return total / len(values)"}
    return EarlierComment(**fields | changes, text=text)


def with_earlier(*comments):
    pr = pull_request()
    pr.earlier = list(comments)
    return pr


@pytest.mark.parametrize(
    "evidence",
    [
        "return total / len(values)",
        "  return   total /\n len(values) ",
        "total / len(values)",
        "    total = sum(values)\n    return total / len(values)",
        "3 +     return total / len(values)",
    ],
)
def test_overlapping_quotes_are_possible_repeats(evidence):
    model = FakeModel(finding(), verdicts=("duplicate",))
    result = review(with_earlier(earlier(evidence=evidence)), model)
    assert model.repeats == {1: ["the earlier comment"]}
    assert result.completed and result.findings == [] and result.rejected == []
    assert [f.title for f in result.duplicates] == ["Empty list crashes"]


@pytest.mark.parametrize(
    "changes",
    [
        {"path": "other.py"},
        {"category": "security"},
        {"evidence": "total = sum(values)"},
        {"evidence": "):"},
        {"evidence": ""},
    ],
)
def test_only_marked_findings_can_be_dropped_as_duplicates(changes):
    model = FakeModel(finding(), verdicts=("duplicate",))
    result = review(with_earlier(earlier(**changes)), model)
    assert not model.repeats
    assert len(result.findings) == 1 and result.duplicates == []


def test_the_verdict_decides_for_a_possible_repeat():
    titles = ["kept", "dropped", "repeated"]
    model = FakeModel(*[finding(title=t) for t in titles], verdicts=("keep", "drop", "duplicate"))
    result = review(with_earlier(earlier()), model)
    assert [f.title for f in result.findings] == ["kept"]
    assert [f.title for f, _ in result.rejected] == ["dropped"]
    assert [f.title for f in result.duplicates] == ["repeated"]


def test_only_the_newest_earlier_comments_are_shown():
    comments = [earlier(text=f"comment {i}") for i in range(MAX_REPEATS + 2)]
    model = FakeModel(finding())
    review(with_earlier(*comments), model)
    assert model.repeats == {1: ["comment 4", "comment 3", "comment 2"]}


def test_the_result_says_which_commit_it_starts_from():
    pr = pull_request()
    pr.since = "abc"
    assert review(pr, FakeModel()).since == "abc"
    assert review(pull_request(), FakeModel()).since == ""
