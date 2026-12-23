import anthropic
import httpx2
import pytest
from fakes import PATCH, FakeModel, finding, pull_request

from reviewbot.review import ChangedFile, review

REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def test_completed_review_returns_findings_and_usage():
    result = review(pull_request(), FakeModel(finding()))
    assert result.completed
    assert [f.line for f in result.findings] == [3]
    assert (result.input_tokens, result.output_tokens) == (100, 20)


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
    assert result.completed and result.reviewed == 0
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
    assert result.unreviewed == ["huge.py"]
    assert result.reviewed == 1


@pytest.mark.parametrize(
    "stop_reason",
    [
        "refusal",
        "max_tokens",
        "schema_enforcement_failed",
        "model_context_window_exceeded",
        "pause_turn",
        "something_new",
        None,
    ],
)
def test_only_end_turn_is_usable(stop_reason):
    # The text is valid, so only the stop reason can reject it.
    result = review(pull_request(), FakeModel(finding(), stop_reason=stop_reason))
    assert not result.completed
    assert result.findings == []
    assert result.reason
    assert result.output_tokens == 20


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "",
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


@pytest.mark.parametrize(
    "error",
    [
        anthropic.APITimeoutError(REQUEST),
        anthropic.APIConnectionError(request=REQUEST),
        anthropic.InternalServerError(
            "overloaded", response=httpx2.Response(529, request=REQUEST), body=None
        ),
    ],
)
def test_api_errors_are_not_finished(error):
    result = review(pull_request(), FakeModel(error=error))
    assert not result.completed
    assert type(error).__name__ in result.reason
