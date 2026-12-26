import json
import shutil
from datetime import UTC, datetime

import httpx
import pytest
from fakes import finding, verdicts_text

from evals import cases, run
from evals.cases import CASES, SPLITS, fingerprint, load_case, load_split
from evals.usage import MeteredTransport, StopRun, Usage
from reviewbot.diff import right_side_lines
from reviewbot.model import API_URL

LITE, FLASH = MODELS = ("gemini-3.5-flash-lite", "gemini-3.8-flash")
BEFORE = "def mean(values):\n    return 0\n"
AFTER = "def mean(values):\n    total = sum(values)\n    return total / len(values)\n"


def write_case(root, case_id="dev-01", kind="planted", before=BEFORE, after=AFTER):
    folder = root / "dev" / case_id
    for name, text in (("before", before), ("after", after)):
        if text is not None:
            (folder / name).mkdir(parents=True)
            (folder / name / "app.py").write_text(text, encoding="utf-8")
    answer = {"path": "app.py", "start_line": 3, "end_line": 3, "quote": "", "category": "bug"}
    answer |= {"cwe": None, "why": "Empty list."}
    data = {"id": case_id, "kind": kind, "title": "Add mean", "body": "Means."}
    data["answer"] = None if kind == "clean" else answer
    (folder / "case.json").write_text(json.dumps(data), encoding="utf-8")
    return folder


@pytest.fixture
def root(tmp_path):
    for number in (1, 2):
        write_case(tmp_path / "cases", f"dev-0{number}")
    return tmp_path / "cases"


def gemini(text, status="completed"):
    step = {"type": "model_output", "content": [{"type": "text", "text": text}]}
    usage = {"total_input_tokens": 100, "total_output_tokens": 20, "total_thought_tokens": 5}
    return httpx.Response(200, json={"status": status, "steps": [step], "usage": usage})


def answer(request):
    """One finding, which the second check keeps."""
    checking = "verdicts" in json.dumps(json.loads(request.content)["response_format"])
    return gemini(verdicts_text("keep") if checking else json.dumps({"findings": [finding()]}))


def start(tmp_path, root, handler=answer, *args, limits=None, sleep=lambda seconds: None):
    path = tmp_path / "limits.json"
    path.write_text(json.dumps({"models": limits or {}}), encoding="utf-8")
    return run.main(
        ["dev", "--results", str(tmp_path / "results"), "--models", *MODELS, *args],
        env={"GEMINI_API_KEY": "key"},
        transport=httpx.MockTransport(handler),
        sleep=sleep,
        cases_root=root,
        limits_path=path,
    )


def saved(tmp_path):
    return run.read_reviews(tmp_path / "results" / "dev")


# Cases


@pytest.mark.parametrize("split", SPLITS)
def test_every_real_case_gives_a_diff_that_matches_its_files(split):
    for case in load_split(split):
        for file in case.pr.files:
            shown = right_side_lines(file.patch)
            source = (file.content or "").split("\n")
            wrong = [n for n, text in shown.items() if source[n - 1] != text]
            assert not wrong, case.id
        if case.answer:
            patches = {f.path: f.patch for f in case.pr.files}
            assert case.answer["start_line"] in right_side_lines(patches[case.answer["path"]])


@pytest.mark.parametrize(
    ("before", "after", "status", "changes", "header"),
    [
        (BEFORE, AFTER, "modified", 3, "@@ -1,2 +1,3 @@"),
        (None, AFTER, "added", 3, "@@ -0,0 +1,3 @@"),
        (BEFORE, None, "removed", 2, "@@ -1,2 +0,0 @@"),
    ],
)
def test_a_case_becomes_what_github_would_send(tmp_path, before, after, status, changes, header):
    file = load_case(write_case(tmp_path, before=before, after=after)).pr.files[0]
    assert (file.status, file.changes, file.content) == (status, changes, after)
    assert file.patch is not None and file.patch.split("\n")[0] == header


def test_the_fingerprint_follows_the_cases(root):
    first = fingerprint("dev", root)
    assert fingerprint("dev", root) == first
    (root / "dev" / "dev-01" / "after" / "app.py").write_text("changed", encoding="utf-8")
    assert fingerprint("dev", root) != first
    assert fingerprint("dev") != fingerprint("scored") and CASES.exists()


# Usage


def test_usage_is_counted_per_pacific_day_and_refused_at_the_limit(tmp_path):
    path, now = tmp_path / "usage.json", [datetime(2026, 12, 24, 7, 59, tzinfo=UTC)]
    usage = Usage(path, {LITE: 1}, lambda: now[0])
    usage.reserve(LITE)
    usage.reserve(FLASH)  # no limit known
    with pytest.raises(StopRun, match="has used its 1 requests for 2026-12-23"):
        Usage(path, {LITE: 1}, lambda: now[0]).reserve(LITE)  # read back from the file
    now[0] = datetime(2026, 12, 24, 8, 0, tzinfo=UTC)  # midnight in California
    usage.reserve(LITE)
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "2026-12-23": {LITE: 1, FLASH: 1},
        "2026-12-24": {LITE: 1},
    }


def meter(tmp_path, handler, **options):
    usage = Usage(tmp_path / "usage.json", {})
    return MeteredTransport(httpx.MockTransport(handler), usage, LITE, **options), usage


def test_requests_are_paced(tmp_path):
    now, slept = [0.0], []

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    transport, _ = meter(
        tmp_path, lambda r: gemini("{}"), per_minute=6, sleep=sleep, clock=lambda: now[0]
    )
    with httpx.Client(transport=transport) as client:
        client.post(API_URL)
        now[0] += 4
        client.post(API_URL)
        client.post("https://x.test/models/m:countTokens")  # neither counted nor paced
        now[0] += 60
        client.post(API_URL)
    assert slept == [6] and transport.waited == 6


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(429, json={"error": {"code": "quota_exceeded"}}), "no free requests left"),
        (httpx.Response(401), "rejected the API key"),
        (httpx.Response(403), "rejected the API key"),
    ],
)
def test_a_used_up_quota_or_bad_key_stops_the_run(tmp_path, response, message):
    transport, _ = meter(tmp_path, lambda r: response)
    with httpx.Client(transport=transport) as client, pytest.raises(StopRun, match=message):
        client.post(API_URL)


def test_a_short_limit_is_left_to_the_bot(tmp_path):
    limit = httpx.Response(429, json={"error": {"code": "rate_limit_exceeded"}})
    transport, _ = meter(tmp_path, lambda r: limit)
    with httpx.Client(transport=transport) as client:
        assert client.post(API_URL).json()["error"]["code"] == "rate_limit_exceeded"


# Runner


def test_a_round_saves_every_review_once(tmp_path, root):
    start(tmp_path, root)
    reviews = saved(tmp_path)
    assert {(r["case"], r["model"], r["run"]) for r in reviews} == {
        (case, model, 1) for case in ("dev-01", "dev-02") for model in MODELS
    }
    first = reviews[0]
    assert first["completed"] and first["posted"] == first["before_check"] == [finding()]
    assert first["input_tokens"] == 200  # both calls
    assert json.loads(first["reply"]) == {"findings": [finding()]}  # not the check's reply
    start(tmp_path, root, lambda request: pytest.fail("nothing is left to review"))
    assert saved(tmp_path) == reviews


def test_each_case_is_reviewed_back_to_back_and_the_first_model_alternates(root):
    order = [(c.id, m, r) for c, m, r in run.schedule(load_split("dev", root), MODELS, 3)]
    pairs = list(zip(order[::2], order[1::2], strict=True))
    assert len(set(order)) == 12
    assert all((a[0], a[2]) == (b[0], b[2]) and a[1] != b[1] for a, b in pairs)
    assert {a[1] for a, _ in pairs} == set(MODELS)


def test_a_limit_stops_without_recording_and_the_round_continues_later(tmp_path, root, capsys):
    # Two requests a review: the second review of this model is refused before it starts.
    start(tmp_path, root, limits={LITE: {"per_day": 2}})
    assert "Run the same command later" in capsys.readouterr().out
    assert sum(r["model"] == LITE for r in saved(tmp_path)) == 1
    assert all(r["completed"] for r in saved(tmp_path))
    start(tmp_path, root)
    assert len(saved(tmp_path)) == 4


def test_unusual_line_breaks_in_a_reply_do_not_break_the_round(tmp_path, root):
    odd = finding(failure="a\u2028b\u2029c\x85d")
    start(tmp_path, root, lambda r: gemini(json.dumps({"findings": [odd]}, ensure_ascii=False)))
    reviews = saved(tmp_path)
    assert len(reviews) == 4 and "\u2028" in reviews[0]["reply"]


@pytest.mark.parametrize("name", ["../elsewhere", "a/b", "a\\b", "..", ".hidden", "/tmp/x", "a b"])
def test_a_round_name_cannot_leave_the_results_folder(tmp_path, root, name):
    with pytest.raises(SystemExit):
        start(tmp_path, root, answer, "--name", name)
    assert not (tmp_path / "results").exists() and not (tmp_path / "elsewhere").exists()


def test_the_key_is_never_saved_or_printed(tmp_path, root, capsys):
    def echo(request):
        return httpx.Response(500, json={"error": {"code": "x", "message": "bad key: key-123"}})

    path = tmp_path / "limits.json"
    path.write_text('{"models": {}}', encoding="utf-8")
    run.main(
        ["dev", "--results", str(tmp_path / "results")],
        env={"GEMINI_API_KEY": "key-123"},
        transport=httpx.MockTransport(echo),
        sleep=lambda seconds: None,
        cases_root=root,
        limits_path=path,
    )
    files = [p.read_text(encoding="utf-8") for p in (tmp_path / "results").rglob("*.*")]
    assert files and not any("key-123" in text for text in [*files, capsys.readouterr().out])


def test_an_unfinished_review_is_recorded_and_five_in_a_row_stop_the_run(tmp_path, root, capsys):
    start(tmp_path, root, lambda r: gemini("not json"), "--runs", "2")
    reviews = saved(tmp_path)
    assert len(reviews) == 5 and not any(r["completed"] for r in reviews)
    assert "5 reviews in a row did not finish" in capsys.readouterr().out


def test_an_unexpected_error_counts_as_unfinished(tmp_path, root):
    def broken(request):
        raise RuntimeError("SECRET")

    start(tmp_path, root, broken)
    assert saved(tmp_path)[0]["reason"] == "internal error (RuntimeError)"


def test_a_round_refuses_to_continue_after_a_change(tmp_path, root):
    start(tmp_path, root)
    write_case(root, "dev-03")
    with pytest.raises(SystemExit, match="different fingerprint"):
        start(tmp_path, root)
    with pytest.raises(SystemExit, match="different runs"):
        start(tmp_path, root, answer, "--runs", "2")


def test_a_round_refuses_to_continue_with_other_settings(tmp_path, root, monkeypatch):
    start(tmp_path, root)
    monkeypatch.setattr(run.model, "MAX_TOKENS", 1)
    with pytest.raises(SystemExit, match="different settings"):
        start(tmp_path, root)


def test_the_fingerprint_follows_the_bot(root, tmp_path, monkeypatch):
    copy = tmp_path / "copy"
    shutil.copytree(cases.ROOT / "src", copy / "src")
    shutil.copy(cases.ROOT / "requirements.txt", copy)
    monkeypatch.setattr(cases, "ROOT", copy)
    first = fingerprint("dev", root)
    (copy / "src" / "reviewbot" / "model.py").write_text("changed", encoding="utf-8")
    second = fingerprint("dev", root)
    (copy / "requirements.txt").write_text("changed", encoding="utf-8")
    assert len({first, second, fingerprint("dev", root)}) == 3


def test_the_log_never_says_what_was_found(tmp_path, root, capsys):
    start(tmp_path, root)
    assert "Empty list" not in capsys.readouterr().out


def test_a_missing_key_is_explained(tmp_path, root):
    with pytest.raises(SystemExit, match="GEMINI_API_KEY is not set"):
        run.main(["dev"], env={}, cases_root=root)
