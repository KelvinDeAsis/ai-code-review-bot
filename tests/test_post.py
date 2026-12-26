import re

import pytest
from fakes import finding

from reviewbot.model import Finding
from reviewbot.post import (
    MARKER,
    build_payload,
    clean,
    fenced,
    last_reviewed,
    read_finding,
    render_comment,
    render_summary,
    stored_commit,
)
from reviewbot.review import ReviewResult


def result(*findings, **changes):
    return ReviewResult(
        findings=[Finding(**f) for f in findings], **{"reviewed": ["app.py"]} | changes
    )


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
        (result(off_diff=2), "Dropped: 2 not on a changed line."),
        (result(off_diff=2), "No findings could be posted."),
        (result(no_evidence=1), "No findings could be posted."),
        (result(unreviewed=[("big.py", "no diff")]), "Partly reviewed"),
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
        result(unreviewed=[("big.py", "no diff")]),
        result(file_limit=True),
        ReviewResult(unreviewed=[("big.py", "no diff")]),
        result(off_diff=1),
        result(no_evidence=1),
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


def test_partial_review_with_findings_says_so():
    text = render_summary(result(finding(), unreviewed=[("big.py", "too large")]))
    assert "Possible problems found: 1" in text and "Partly reviewed" in text
    assert "big.py: too large" in text


def test_the_comment_has_the_marker_model_commit_and_files():
    text = render_comment(
        result(skipped=[("dist/a.js", "generated or vendored folder")], other_files=2),
        model="gemini-test",
        commit="0123456789abcdef",
    )
    assert text.startswith(MARKER)
    assert "Model: gemini-test" in text and "Commit: 0123456" in text and "789abc" not in text
    assert "Files reviewed: 1" in text and "- app.py" in text
    assert "dist/a.js: generated or vendored folder" in text
    assert "2 files of other types" in text


def test_an_unfinished_review_does_not_claim_reviewed_files():
    text = render_summary(ReviewResult(completed=False, reason="x", reviewed=["app.py"]))
    assert "Files reviewed" not in text


def test_long_file_lists_are_capped():
    names = [f"f{i}.py" for i in range(30)]
    text = render_summary(result(reviewed=names, unreviewed=[(n, "r") for n in names]))
    assert "f19.py" in text and "f20.py" not in text
    assert text.count("and 10 more") == 2


def test_file_names_are_made_inert():
    text = render_comment(
        result(reviewed=["@octocat.py"], unreviewed=[("<img>.py", "r")]), model="m", commit="c"
    )
    assert "@octocat" not in text and "<img>" not in text


def test_listed_findings_stay_below_the_comment_limit():
    many = [finding(evidence="x" * 5000, failure="y" * 5000) for _ in range(100)]
    text = render_comment(result(*many), model="m", commit="c", list_findings=True)
    assert len(text) < 65_536
    assert "more findings not shown" in text
    assert text.count("```") % 2 == 0


def rejected(*reasons):
    return [(Finding(**finding(title="gone")), reason) for reason in reasons]


def test_the_dropped_line_lists_only_non_zero_parts():
    text = render_summary(result(off_diff=1, no_evidence=2, rejected=rejected("r")))
    assert (
        "Dropped: 1 not on a changed line, 2 without matching code, 1 by the second check." in text
    )
    assert "Dropped: 2 without matching code." in render_summary(result(no_evidence=2))
    assert "Dropped" not in render_summary(result(finding()))


def test_findings_rejected_by_the_check_leave_a_clean_result():
    text = render_summary(result(rejected=rejected("SECRET", "SECRET")))
    assert "No problems found." in text and "Dropped: 2 by the second check." in text
    assert "SECRET" not in text and "gone" not in text
    mixed = render_summary(result(no_evidence=1, rejected=rejected("r")))
    assert "No findings could be posted." in mixed


HOSTILE = [
    "@octocat @org/team",
    "fixes #12, owner/repo#3 and GH-4",
    "<img src=x> <script>",
    "[go](https://evil.example) ![i](http://evil.example/i.png) www.evil.example",
    "<!-- ai-code-review-bot --> <!--",
    "```\n@octocat\n```\n<img>",
    "````\n~~~\n[x]: https://evil.example",
]


@pytest.mark.parametrize(
    ("text", "live"),
    [
        ("_www.evil.example", "www."),
        ("_GH-4", "GH-4"),
        ("octocatgh-4", "gh-4"),
        ("github.com/octocat/Hello-World/issues/1", "issues/1"),
        ("octocat/Hello-World/pull/1", "pull/1"),
        ("/discussions/1", "discussions/1"),
        ("CVE-2021-44228", "CVE-2"),
        ("GHSA-jfh8-c2jp-5v3q", "GHSA-j"),
        ("xCVE-2021-44228", "CVE-2"),
        ("see 7fd1a60b01f91b314f59955a4e4d4e80d8edf11d", "7fd1a60"),
        ("_7fd1a60_", "7fd1a60"),
    ],
)
def test_text_github_would_link_or_render_is_broken_up(text, live):
    # Each of these was live in GitHub's own Markdown renderer without the break.
    assert live not in clean(text, 100)


def test_dollar_signs_do_not_become_math():
    # GitHub renders `\\$x\\$` as math even though the dollar signs are escaped.
    assert clean("${a}/${b}", 100) == "\u200b\\${a}/\u200b\\${b}"


def test_ordinary_words_are_left_alone():
    text = "The high-level fee is 10000 for code 0xdeadbeef00 and deadline."
    assert clean(text, 100) == text


def outside_fences(markdown):
    """What GitHub would interpret: everything that is not inside a code fence."""
    kept, fence = [], ""
    for line in markdown.split("\n"):
        ticks = len(line) - len(line.lstrip("`"))
        if fence:
            fence = "" if line == fence else fence
        elif ticks >= 3:
            fence = line[:ticks]
        else:
            kept.append(line)
    assert not fence, "a code fence was left open"
    return "\n".join(kept)


@pytest.mark.parametrize("hostile", HOSTILE)
def test_hostile_text_is_inert_everywhere(hostile):
    bad = finding(title=hostile, failure=hostile, evidence=hostile, path=f"{hostile}.py")
    review_result = result(
        bad,
        reviewed=[bad["path"]],
        unreviewed=[(bad["path"], "r")],
        skipped=[(bad["path"], "r")],
    )
    bodies = [
        build_payload(review_result, "abc")["comments"][0]["body"],
        render_comment(review_result, "m", "c", "note", True).removeprefix(MARKER),
        render_summary(review_result, "m", "c", "note", True),
    ]
    for body in bodies:
        text = outside_fences(body)
        assert not re.search(r"@\w", text)
        assert not re.search(r"#\d|GH-\d", text)
        assert "<" not in text and "![" not in text
        assert not re.search(r"(?<!\\)\[", text)
        assert "://" not in text and "www." not in text


SHA = "0123456789" * 4


def posted_body(**changes):
    return build_payload(result(finding(**changes)), SHA)["comments"][0]["body"]


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"category": "security", "severity": "high"},
        {"evidence": "a = 1\n\n    b = `x`\n```\n````\nend"},
        {"title": "**bold** `code`\nnext", "failure": "one\n\n```\ntwo\n```"},
    ],
)
def test_a_posted_finding_can_be_read_back(changes):
    body = posted_body(**changes)
    for stored in (body, body.replace("\n", "\r\n"), body + "\n"):
        comment = read_finding("app.py", stored)
        assert comment.path == "app.py"
        assert comment.category == finding(**changes)["category"]
        assert comment.evidence == finding(**changes)["evidence"]
        assert "bug: " in comment.text or "security: " in comment.text


@pytest.mark.parametrize(
    "body",
    [
        "",
        "Looks good to me",
        "**Medium style: x**\n\ny\n\n```\nz\n```",
        "**Medium bug: x**\n\ny",
        "**Medium bug: x**\n\ny\n\n```\nz",
        "quoted\n**Medium bug: x**\n\ny\n\n```\nz\n```",
        "**Medium bug: x**\n\ny\n\n```\nz\n```\nI disagree",
    ],
)
def test_other_comments_are_not_read_as_findings(body):
    assert read_finding("app.py", body) is None


def test_the_text_of_an_earlier_comment_is_capped():
    body = f"**Medium bug: x**\n\ny\n\n```\n{'z' * 60_000}\n```"
    assert len(read_finding("app.py", body).text) < 2500


def test_the_status_comment_stores_the_reviewed_commit_and_base():
    text = render_comment(result(), "m", "c", reviewed=SHA, base="main")
    assert last_reviewed(text, "main") == SHA
    assert last_reviewed(text.replace("\n", "\r\n"), "main") == SHA
    assert last_reviewed(text, "release") == ""
    assert last_reviewed(render_comment(result(), "m", "c", base="main"), "main") == ""


def test_a_hostile_branch_name_stays_out_of_the_comment():
    text = render_comment(result(), "m", "c", reviewed=SHA, base="--><b>x</b>")
    assert "<b>" not in text
    assert last_reviewed(text, "--><b>x</b>") == SHA


STORED = stored_commit(SHA, "main")


@pytest.mark.parametrize(
    "text",
    [
        "",
        STORED,
        f"{MARKER}\n\n{STORED}",
        f"{MARKER}\n<!-- reviewed: {SHA} -->\n",  # written before the base was stored
        f"{MARKER}\n{STORED.replace(SHA, SHA[:7])}",
        f"{MARKER}\n{STORED.replace(SHA, SHA[:39] + '/')}",
        f"{MARKER}\n{STORED.strip()} and more\n",
    ],
)
def test_only_a_full_commit_right_after_the_marker_counts(text):
    assert last_reviewed(text, "main") == ""


def test_quoted_code_cannot_store_a_commit():
    hostile = f"{MARKER}\n{STORED}"
    bad = finding(title=hostile, failure=hostile, evidence=hostile)
    assert last_reviewed(render_comment(result(bad), "m", "c", hostile, True), "main") == ""


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, "No problems found in the changes since `0123456`."),
        ({"reviewed": []}, "Nothing to review in the changes since `0123456`."),
        ({"no_evidence": 1}, "No findings could be posted."),
        ({"unreviewed": [("a.py", "r")]}, "**Partly reviewed:**"),
        (
            {"duplicates": [Finding(**finding())]},
            "No new problems found in the changes since `0123456`.",
        ),
    ],
)
def test_the_headline_after_a_new_commits_review(changes, expected):
    text = render_summary(result(since=SHA, **changes))
    assert expected in text and "No problems found." not in text


def test_duplicates_are_counted():
    repeated = [Finding(**finding(title="again"))] * 2
    text = render_summary(result(finding(), duplicates=repeated))
    assert "Possible problems found: 1." in text
    assert "Not repeated: 2 already in earlier comments." in text and "again" not in text
    assert "Not repeated" not in render_summary(result(finding()))
