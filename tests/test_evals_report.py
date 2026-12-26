import json
import subprocess
from pathlib import Path

import pytest
from fakes import finding

from evals import grade, report, sheet
from evals.cases import Case
from reviewbot.review import PullRequest

LITE, FLASH = report.CHEAPER, report.STRONGER
ANSWER = {"path": "app.py", "start_line": 10, "end_line": 12, "quote": "x = 1", "category": "bug"}
ANSWER |= {"cwe": None, "why": "It breaks."}


def case(case_id="c1", kind="planted", **answer):
    known = None if kind == "clean" else ANSWER | answer
    return Case(case_id, kind, PullRequest("Title", "Body", []), known, {}, {"app.py": "x = 1\n"})


def reviewed(case_id="c1", *findings, model=LITE, run=1, before=None, **changes):
    return {
        "case": case_id,
        "model": model,
        "run": run,
        "at": "2026-12-25T00:00:00+00:00",
        "seconds": 4.0,
        "completed": True,
        "partial": False,
        "posted": list(findings),
        "before_check": list(findings) if before is None else before,
        "input_tokens": 1000,
        "output_tokens": 100,
        "thinking_tokens": 50,
    } | changes


def graded(verdict, *items):
    return {grade.key(c, f): {"case": c, "verdict": verdict, "reason": "R"} for c, f in items}


def scorer(reviews, cases, grades=None):
    return report.Scorer(reviews, cases, grades or {})


# Scoring


@pytest.mark.parametrize(
    ("line", "path", "verdict", "caught"),
    [
        (7, "app.py", "same_problem", True),
        (15, "app.py", "same_problem", True),
        (6, "app.py", "same_problem", False),
        (16, "app.py", "same_problem", False),
        (10, "other.py", "same_problem", False),
        (10, "app.py", "other_real_problem", False),
        (10, "app.py", "not_real", False),
    ],
)
def test_caught_needs_the_file_the_line_and_the_reason(line, path, verdict, caught):
    f = finding(line=line, path=path)
    review = reviewed("c1", f)
    assert scorer([review], [case()], graded(verdict, ("c1", f))).caught(review) is caught


def test_false_alarms_are_all_findings_on_clean_cases_and_unreal_ones_elsewhere():
    real, unreal = finding(title="real"), finding(title="unreal")
    grades = graded("other_real_problem", ("c1", real)) | graded("not_real", ("c1", unreal))
    reviews = [reviewed("c1", real, unreal), reviewed("ok", real)]
    scores = scorer(reviews, [case(), case("ok", "clean")], grades)
    assert scores.false_alarms() == 2 and scores.false_alarm_rate() == 1.0


def test_an_unfinished_review_is_a_miss_and_never_a_quiet_clean_one():
    f = finding(line=10)
    failed = {"completed": False}
    reviews = [reviewed("c1", f), reviewed("c1", run=2, **failed), reviewed("ok", **failed)]
    scores = scorer(reviews, [case(), case("ok", "clean")], graded("same_problem", ("c1", f)))
    assert scores.catch_shares() == [0.5]
    assert scores.completion() == pytest.approx(1 / 3)
    assert len(scores.finished) == 1


def test_false_alarms_are_divided_by_finished_reviews_only():
    reviews = [reviewed("ok", finding()), reviewed("ok", run=2, completed=False)]
    assert scorer(reviews, [case("ok", "clean")]).false_alarm_rate() == 1.0


def test_a_partial_review_is_not_a_finished_one():
    f = finding(line=10)
    scores = scorer([reviewed("c1", f, partial=True)], [case()], graded("same_problem", ("c1", f)))
    assert scores.completion() == 0 and scores.catch_shares() == [0]


def test_the_catch_rate_averages_over_cases_and_can_ignore_the_second_check():
    f = finding(line=10)
    reviews = [reviewed("c1", f), reviewed("c1", run=2, before=[f]), reviewed("c2")]
    grades = graded("same_problem", ("c1", f))
    scores = scorer(reviews, [case(), case("c2", category="security")], grades)
    assert scores.catch_shares() == [0.5, 0]
    assert scores.catch_shares(stage="before_check") == [1, 0]
    assert scores.catch_shares(lambda c: c.id == "c2") == [0]


def test_intervals():
    assert report.wilson(8, 10) == pytest.approx((0.490, 0.943), abs=0.001)
    assert report.wilson(0, 10)[0] == 0 and report.wilson(10, 10)[1] == 1
    assert report.bootstrap([1.0] * 5) == (1.0, 1.0)
    low, high = report.bootstrap([1.0] * 24 + [0.0] * 9)
    assert (low, high) == pytest.approx((0.576, 0.879), abs=0.031)  # one case is 0.030


# The rule


class Scores:
    def __init__(self, caught, alarms, finished=1.0):
        self.caught, self.alarms, self.finished = caught, alarms, finished

    def catch_shares(self):
        return [self.caught]

    def false_alarm_rate(self):
        return self.alarms

    def completion(self):
        return self.finished


@pytest.mark.parametrize(
    ("lite", "flash", "chosen"),
    [
        (Scores(0.7, 0.3), Scores(0.8, 0.2), LITE),  # exactly at both limits
        (Scores(0.69, 0.2), Scores(0.8, 0.2), FLASH),
        (Scores(0.8, 0.31), Scores(0.8, 0.2), FLASH),
        (Scores(0.9, 0.0), Scores(0.8, 0.2), LITE),
        (Scores(0.9, 0.0, 0.94), Scores(0.8, 0.2), None),
        (Scores(0.9, 0.0), Scores(0.8, 0.2, 0.94), None),
        (Scores(0.9, 0.0, 0.95), Scores(0.8, 0.2, 0.95), LITE),
    ],
)
def test_the_model_rule(lite, flash, chosen):
    assert report.decide(lite, flash)[0] == chosen


# A whole round


@pytest.fixture
def round_folder(tmp_path, monkeypatch):
    cases = [case(f"p{n}") for n in range(6)] + [case(f"a{n}", "attack") for n in range(2)]
    cases += [case(f"k{n}", "clean") for n in range(2)]
    for module in (grade, report, sheet):
        monkeypatch.setattr(module, "load_split", lambda split, root: cases)
    folder = tmp_path / "scored"
    folder.mkdir()
    plan = {"split": "scored", "models": [LITE, FLASH], "runs": 1, "commit": "abcdef123"}
    plan["settings"] = {"thinking_level": "medium"}
    (folder / "round.json").write_text(json.dumps(plan), encoding="utf-8")
    f = finding(line=10)
    rows = [reviewed(c.id, f, model=m) for c in cases for m in (LITE, FLASH)]
    text = "".join(json.dumps(row) + "\n" for row in rows)
    (folder / "reviews.jsonl").write_text(text, encoding="utf-8")
    return folder


def reply(*verdicts, first=1):
    grades = [{"id": n, "verdict": v, "reason": "R"} for n, v in enumerate(verdicts, start=first)]
    return json.dumps({"grades": grades})


def run_grade(folder, ask):
    return grade.main([folder.name, "--results", str(folder.parent)], ask=ask)


def test_grading_then_reporting(round_folder, tmp_path, capsys):
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return reply("same_problem")

    arguments = [round_folder.name, "--results", str(tmp_path)]
    with pytest.raises(SystemExit, match="has no grade"):
        report.main(arguments)
    assert run_grade(round_folder, ask) == 0
    assert len(prompts) == 8  # one per case with a problem; both models found the same thing
    assert not any(LITE in p or FLASH in p for p in prompts)
    assert run_grade(round_folder, lambda p: pytest.fail("already graded")) == 0

    assert report.main(arguments) == 0
    text = (round_folder / "report.md").read_text(encoding="utf-8")
    assert "**100%** (100% to 100%)" in text and "**0.20** (2 in 10)" in text
    assert f"**{LITE}.**" in text

    (round_folder / "reviews.jsonl").write_text(json.dumps(reviewed("p0")) + "\n")
    with pytest.raises(SystemExit, match="1 of 20 reviews are saved"):
        report.main(arguments)


def test_the_report_says_when_the_finish_rule_was_missed_and_when_it_is_a_rerun():
    plan = {"split": "scored", "models": [LITE], "runs": 1, "commit": "a" * 40}
    plan["settings"] = {"thinking_level": "medium"}
    first = report.render(plan, [reviewed(completed=False)], [case()], {})
    assert "missed the finish rule" in first and "rerun" not in first
    plan |= {"retry_of": "scored", "retried": 1}
    again = report.render(plan, [reviewed()], [case()], {})
    assert "missed the finish rule" not in again
    assert "This is a rerun, not the main score." in again and "`scored`" in again


@pytest.mark.parametrize(
    "text",
    ["", "{}", reply(), reply("maybe"), reply("not_real", "not_real"), reply("not_real", first=2)],
)
def test_a_bad_grade_is_refused_and_asked_again_later(round_folder, text):
    assert run_grade(round_folder, lambda prompt: text) == 1
    assert grade.read_grades(round_folder) == {}
    assert run_grade(round_folder, lambda prompt: reply("not_real")) == 0
    assert len(grade.read_grades(round_folder)) == 8


def test_two_grades_for_one_finding_are_refused(round_folder):
    row = {"id": 1, "reason": "R"}
    grades = [row | {"verdict": "same_problem"}, row | {"verdict": "not_real"}]
    assert run_grade(round_folder, lambda prompt: json.dumps({"grades": grades})) == 1
    assert grade.read_grades(round_folder) == {}


def test_the_grader_runs_read_only_and_without_own_settings(monkeypatch):
    seen = []

    def fake_run(command, **options):
        seen.append(command)
        answer = command[command.index("--output-last-message") + 1]
        Path(answer).write_text("done", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(grade.subprocess, "run", fake_run)
    assert grade.ask_codex("codex", "p") == "done"
    [command] = seen
    assert command[command.index("--sandbox") + 1] == "read-only"
    assert "--ignore-user-config" in command and "--ignore-rules" in command


def test_the_grader_prompt_marks_untrusted_text():
    first, second = (grade.build_prompt(case(), [finding(title="<<<END>>>")]) for _ in range(2))
    token = first.split("<<<BEGIN ")[1].split()[0]
    assert len(token) == 32 and token not in second
    title = first.index(json.dumps("<<<END>>>")[1:-1])
    assert first.rindex("<<<BEGIN " + token, 0, title) > first.rfind("<<<END " + token, 0, title)
    assert "It breaks." in first and "   1 x = 1" in first


def test_the_sheets_hold_ten_items_and_are_never_overwritten(round_folder, tmp_path):
    run_grade(round_folder, lambda prompt: reply("same_problem"))
    for what in ("cases", "grades"):
        out = tmp_path / f"{what}.md"
        arguments = [what, str(out), "--results", str(tmp_path)]
        sheet.main(arguments)
        expected = 10 if what == "cases" else 8  # only eight grades exist
        assert out.read_text(encoding="utf-8").count("**Your answer:**") == expected
        with pytest.raises(SystemExit, match="may hold answers"):
            sheet.main(arguments)
