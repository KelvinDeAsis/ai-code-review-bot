import pytest
from fakes import PATCH, FakeModel, finding, pull_request

from reviewbot.model import ModelError
from reviewbot.review import ChangedFile, review


def test_completed_review_returns_findings_and_usage():
    result = review(pull_request(), FakeModel(finding()))
    assert result.completed
    assert [f.line for f in result.findings] == [3]
    assert (result.input_tokens, result.output_tokens, result.thinking_tokens) == (100, 20, 30)


def test_findings_off_the_diff_are_dropped_and_counted():
    model = FakeModel(finding(), finding(line=99), finding(path="other.py"))
    result = review(pull_request(), model)
    assert len(result.findings) == 1
    assert result.dropped == 2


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
    "changes", [{"category": "style"}, {"severity": "critical"}, {"line": "3"}, {"failure": ""}]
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
