import re

import pytest
from fakes import finding

from reviewbot.model import Finding
from reviewbot.post import build_payload, clean, fenced, render_summary
from reviewbot.review import ReviewResult


def result(*findings, **changes):
    return ReviewResult(findings=[Finding(**f) for f in findings], reviewed=1, **changes)


def test_payload_shape():
    payload = build_payload(result(finding()), "abc123")
    assert payload["commit_id"] == "abc123"
    assert payload["event"] == "COMMENT"
    assert payload["body"]
    [comment] = payload["comments"]
    assert set(comment) == {"path", "line", "side", "body"}
    assert (comment["path"], comment["line"], comment["side"]) == ("app.py", 3, "RIGHT")
    assert "ZeroDivisionError" in comment["body"]
    assert "```\nreturn total / len(values)\n```" in comment["body"]


@pytest.mark.parametrize(
    "hostile",
    [
        "ping @octocat and @org/team",
        "<img src=x onerror=alert(1)> <!-- hide",
        "![x](https://evil.example/p.png)",
        "[click](https://evil.example)",
        "see http://evil.example or www.evil.example",
        "fixes #12 and GH-7",
        "[ref]: https://evil.example",
    ],
)
def test_model_text_is_made_inert(hostile):
    text = clean(hostile, 500)
    assert not re.search(r"@\w", text)
    assert "<" not in text and ">" not in text
    assert not re.search(r"(?<!\\)\[", text)
    assert "://" not in text and "www." not in text
    assert not re.search(r"#\d|GH-\d", text)


def test_clean_flattens_lines_and_caps_length():
    assert clean("a\n\n# heading\r\nb", 500) == "a #\u200b heading b"
    assert len(clean("a" * 1000, 100)) <= 103


@pytest.mark.parametrize("evidence", ["```\n@octocat", "x\n````\n<img>", "~~~\n```"])
def test_evidence_cannot_leave_its_fence(evidence):
    block = fenced(evidence, 500)
    fence = block.split("\n", 1)[0]
    assert set(fence) == {"`"} and block.endswith("\n" + fence)
    inner = block[len(fence) + 1 : -len(fence) - 1]
    assert fence not in inner


def test_long_evidence_is_capped():
    assert len(fenced("x" * 10_000, 1000)) < 1100


@pytest.mark.parametrize(
    ("review_result", "expected"),
    [
        (result(), "No problems found"),
        (ReviewResult(), "No supported files"),
        (result(dropped=2), "2 findings dropped"),
        (result(unreviewed=["big.py"]), "big.py"),
        (ReviewResult(completed=False, reason="it timed out"), "did not finish"),
    ],
)
def test_summary_outcomes(review_result, expected):
    assert expected in render_summary(review_result)


@pytest.mark.parametrize(
    "review_result",
    [
        ReviewResult(completed=False, reason="x"),
        ReviewResult(),
        result(unreviewed=["big.py"]),
        result(dropped=1),
    ],
)
def test_summary_never_calls_an_incomplete_review_clean(review_result):
    assert "No problems found" not in render_summary(review_result)


def test_summary_shows_all_three_token_counts():
    text = render_summary(result(input_tokens=7, output_tokens=3, thinking_tokens=5))
    assert "Tokens: 7 in, 3 out, 5 thinking." in text


def test_summary_can_list_findings_and_cleans_them():
    text = render_summary(
        result(finding(title="hi @octocat")), note="GitHub rejected it.", list_findings=True
    )
    assert "GitHub rejected it." in text
    assert "app.py:3" in text and "@octocat" not in text
