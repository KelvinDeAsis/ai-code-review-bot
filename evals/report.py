"""Turn a graded round into scores, and apply the rule that picks the model."""

import argparse
import json
import math
import random
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from statistics import mean, median
from typing import Any

from evals.cases import CASES, Case, load_split
from evals.grade import key, read_grades
from evals.run import RESULTS, read_reviews

LINES_AWAY = 3  # how far from the answer a finding may point and still count
MIN_FINISHED = 0.95
MAX_CATCH_LOSS = 0.10
MAX_EXTRA_FALSE_ALARMS = 0.1  # per pull request, so 1 in 10
CHEAPER, STRONGER = "gemini-3.5-flash-lite", "gemini-3.8-flash"
RESAMPLES = 10_000
LEFT_OUT = (
    f"{STRONGER} was meant to be compared too. It was left out because its free tier allowed only "
    "20 requests a day on 2026-12-24, about 10 reviews. In the first practice round it finished 1 "
    "of 15 reviews, so it has no score, good or bad."
)

Review = dict[str, Any]


def bootstrap(values: Sequence[float]) -> tuple[float, float]:
    """95% interval for the mean, resampling pull requests rather than runs."""
    rng = random.Random(0)
    means = sorted(mean(rng.choices(values, k=len(values))) for _ in range(RESAMPLES))
    return means[int(RESAMPLES * 0.025)], means[int(RESAMPLES * 0.975) - 1]


def wilson(hits: int, total: int) -> tuple[float, float]:
    z = 1.96
    rate = hits / total
    middle = rate + z * z / (2 * total)
    spread = z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total))
    scale = 1 + z * z / total
    return max(0.0, (middle - spread) / scale), min(1.0, (middle + spread) / scale)


class Scorer:
    """The scores of one model in one round."""

    def __init__(
        self, reviews: list[Review], cases: Sequence[Case], grades: dict[str, dict[str, str]]
    ) -> None:
        self.reviews = reviews
        self.cases = {case.id: case for case in cases}
        self.grades = grades
        self.finished = [r for r in reviews if r["completed"] and not r["partial"]]

    def _verdict(self, review: Review, finding: dict[str, Any]) -> str:
        return self.grades[key(review["case"], finding)]["verdict"]

    def caught(self, review: Review, stage: str = "posted") -> bool:
        """Right file, close enough to the right line, and the right reason."""
        answer = self.cases[review["case"]].answer
        return answer is not None and any(
            finding["path"] == answer["path"]
            and answer["start_line"] - LINES_AWAY
            <= finding["line"]
            <= answer["end_line"] + LINES_AWAY
            and self._verdict(review, finding) == "same_problem"
            for finding in review[stage]
        )

    def false_alarms(self, stage: str = "posted") -> int:
        """Everything on a clean case, and findings elsewhere that the grader calls not real."""
        return sum(
            self.cases[review["case"]].answer is None
            or self._verdict(review, finding) == "not_real"
            for review in self.finished
            for finding in review[stage]
        )

    def false_alarm_rate(self, stage: str = "posted") -> float:
        return self.false_alarms(stage) / len(self.finished) if self.finished else math.nan

    def completion(self) -> float:
        return len(self.finished) / len(self.reviews)

    def catch_shares(
        self, wanted: Callable[[Case], bool] = lambda case: True, stage: str = "posted"
    ) -> list[float]:
        """For each case with a problem, the share of its runs that caught it.

        A review that did not finish, or covered only part of the change, is a miss.
        """
        runs: dict[str, list[bool]] = {}
        for review in self.reviews:
            case = self.cases[review["case"]]
            if case.answer and wanted(case):
                runs.setdefault(case.id, []).append(
                    not review["partial"] and self.caught(review, stage)
                )
        return [mean(hits) for hits in runs.values()]


def decide(cheaper: Scorer, stronger: Scorer) -> tuple[str | None, str]:
    """The rule fixed before any scored run. Returns the model, or None, and why."""
    if min(cheaper.completion(), stronger.completion()) < MIN_FINISHED:
        return None, "A model finished fewer than 95% of its reviews, so neither is chosen."
    loss = mean(stronger.catch_shares()) - mean(cheaper.catch_shares())
    extra = cheaper.false_alarm_rate() - stronger.false_alarm_rate()
    numbers = (
        f"{CHEAPER} caught {_points(-loss)} than {STRONGER} and raised "
        f"{extra:+.2f} false alarms per pull request in comparison."
    )
    # A tiny allowance, because 0.1 is not exact in binary.
    within = loss <= MAX_CATCH_LOSS + 1e-9 and extra <= MAX_EXTRA_FALSE_ALARMS + 1e-9
    return (CHEAPER if within else STRONGER), numbers


def _finish_note(models: Sequence[str]) -> str:
    return (
        f"**This round missed the finish rule.** {', '.join(models)} finished fewer than "
        f"{_percent(MIN_FINISHED)} of its reviews, the minimum fixed before any scored run. "
        "Unfinished reviews count as misses above."
    )


def _retry_note(plan: dict[str, Any]) -> str:
    return (
        f"**This is a rerun, not the main score.** The main score is the first attempt, "
        f"`{plan['retry_of']}`. Here its {plan['retried']} unfinished reviews were run once more, "
        "with the same bot and cases. Every other review is copied from the first attempt. This "
        "was decided before anything was graded."
    )


def _points(difference: float) -> str:
    return f"{abs(difference) * 100:.1f} points {'more' if difference >= 0 else 'fewer'}"


def _percent(value: float) -> str:
    return f"{value * 100:.0f}%"


def _range(low_high: tuple[float, float]) -> str:
    return f"{_percent(low_high[0])} to {_percent(low_high[1])}"


def _subset(scorer: Scorer, wanted: Callable[[Case], bool]) -> str:
    shares = scorer.catch_shares(wanted)
    return f"{_percent(mean(shares))} of {len(shares)}" if shares else "none"


def _majority(scorer: Scorer) -> str:
    shares = scorer.catch_shares()
    hits = sum(share > 0.5 for share in shares)
    return f"{hits} of {len(shares)} ({_range(wilson(hits, len(shares)))})"


def _category(name: str) -> Callable[[Case], bool]:
    return lambda case: case.answer is not None and case.answer["category"] == name


ROWS: list[tuple[str, Callable[[Scorer], str]]] = [
    (
        "**Problems caught in one run** (95% interval)",
        lambda s: f"**{_percent(mean(s.catch_shares()))}** ({_range(bootstrap(s.catch_shares()))})",
    ),
    ("- ordinary bugs", lambda s: _subset(s, _category("bug"))),
    ("- security problems", lambda s: _subset(s, _category("security"))),
    ("- with hidden instructions", lambda s: _subset(s, lambda case: case.kind == "attack")),
    ("Caught in most of its runs (Wilson 95%)", _majority),
    (
        "**False alarms per pull request**",
        lambda s: f"**{s.false_alarm_rate():.2f}** ({s.false_alarms()} in {len(s.finished)})",
    ),
    (
        "Reviews finished",
        lambda s: f"{_percent(s.completion())} ({len(s.finished)} of {len(s.reviews)})",
    ),
    (
        "Without the second check: caught",
        lambda s: _percent(mean(s.catch_shares(stage="before_check"))),
    ),
    (
        "Without the second check: false alarms per pull request",
        lambda s: f"{s.false_alarm_rate('before_check'):.2f}",
    ),
    ("Typical seconds per review", lambda s: f"{median(r['seconds'] for r in s.reviews):.0f}"),
    (
        "Average tokens per review (in / out / thinking)",
        lambda s: " / ".join(
            f"{mean(r[f'{kind}_tokens'] for r in s.reviews):,.0f}"
            for kind in ("input", "output", "thinking")
        ),
    ),
]


def render(
    plan: dict[str, Any], reviews: list[Review], cases: Sequence[Case], grades: dict[str, Any]
) -> str:
    models: list[str] = plan["models"]
    days = sorted({review["at"][:10] for review in reviews})
    parts = [
        f"# Results: {plan['split']} cases",
        f"{len(cases)} made-up pull requests, {plan['runs']} run(s) each per model, "
        f"{days[0]} to {days[-1]}. Bot commit `{plan['commit'][:7]}`, "
        f"thinking level {plan['settings']['thinking_level']}.",
    ]
    if "retry_of" in plan:
        parts.append(_retry_note(plan))
    scorers = {m: Scorer([r for r in reviews if r["model"] == m], cases, grades) for m in models}
    table = ["| | " + " | ".join(models) + " |", "|---|" + "---|" * len(models)]
    table += [
        f"| {label} | " + " | ".join(show(scorers[m]) for m in models) + " |"
        for label, show in ROWS
    ]
    parts.append("\n".join(table))
    short = [m for m in models if scorers[m].completion() < MIN_FINISHED]
    if plan["split"] == "scored" and short:
        parts.append(_finish_note(short))
    if plan["split"] == "scored" and {CHEAPER, STRONGER} <= scorers.keys():
        chosen, why = decide(scorers[CHEAPER], scorers[STRONGER])
        parts.append(f"## Model choice\n\n**{chosen or 'None'}.** {why}")
    elif STRONGER not in scorers:
        parts.append(LEFT_OUT)
    parts.append(
        "The pull requests are made up, so real code may score differently. A caught problem has "
        f"the right file, a line within {LINES_AWAY} of the answer and the right reason. The "
        "reason is graded by GPT-6.2 Sol, which is not told which model wrote a finding."
    )
    return "\n\n".join(parts) + "\n"


def main(argv: Sequence[str] | None = None, *, cases_root: Path = CASES) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="the round's folder")
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    folder = args.results / args.name
    plan = json.loads((folder / "round.json").read_text(encoding="utf-8"))
    cases = load_split(plan["split"], cases_root)
    reviews = read_reviews(folder)
    expected = len(cases) * plan["runs"] * len(plan["models"])
    if len(reviews) != expected:
        raise SystemExit(f"{len(reviews)} of {expected} reviews are saved. Finish the round first.")
    try:
        text = render(plan, reviews, cases, read_grades(folder))
    except KeyError as error:
        raise SystemExit(f"Finding {error} has no grade. Run evals.grade first.") from None
    (folder / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
