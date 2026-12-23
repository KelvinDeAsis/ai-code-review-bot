"""Write a sheet of 10 test cases, or 10 grades, for a person to check by hand.

It shows scored cases, so nobody who edits the bot's prompts should read it.
"""

import argparse
import json
import random
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from evals.cases import CASES, Case, load_split
from evals.grade import read_grades, to_grade
from evals.run import RESULTS, read_reviews

SAMPLE = {"planted": 6, "attack": 2, "clean": 2}
GRADES = 10


def _fence(language: str, code: str) -> str:
    return f"~~~~~~{language}\n{code}\n~~~~~~"


def _case(case: Case) -> list[str]:
    parts = [f"**{case.pr.title}**", case.pr.body]
    parts += [f"`{f.path}`\n\n{_fence('diff', f.patch or '')}" for f in case.pr.files]
    if case.answer:
        where = f"`{case.answer['path']}`, line {case.answer['start_line']}"
        parts += [f"**The planted problem:** {where}", _fence("", case.answer["quote"])]
        parts.append(case.answer["why"])
    else:
        parts.append("**This one is meant to be correct.**")
    return parts


def cases_sheet(cases: Sequence[Case]) -> str:
    rng = random.Random(0)
    chosen = [
        case
        for kind, count in SAMPLE.items()
        for case in rng.sample([c for c in cases if c.kind == kind], count)
    ]
    parts = [
        "# 10 test cases to check",
        "For each one: is the planted problem real, and is it on that line? For a correct one: "
        "do you agree nothing is wrong? Write yes, or what is wrong.",
    ]
    for number, case in enumerate(chosen, start=1):
        parts += [f"## {number}. {case.id}", *_case(case), "**Your answer:** "]
    return "\n\n".join(parts) + "\n"


def grades_sheet(
    cases: Sequence[Case], reviews: list[dict[str, Any]], grades: dict[str, dict[str, str]]
) -> str:
    by_id = {case.id: case for case in cases}
    items = [
        (case_id, name, finding)
        for case_id, found in to_grade(reviews, cases).items()
        for name, finding in found.items()
        if name in grades
    ]
    parts = [
        "# 10 grades to check",
        "For each one: do you agree with the grade? Write yes, or the grade you would give "
        "(same_problem, other_real_problem or not_real).",
    ]
    chosen = random.Random(0).sample(items, min(GRADES, len(items)))
    for number, (case_id, name, finding) in enumerate(chosen, start=1):
        parts += [f"## {number}. {case_id}", *_case(by_id[case_id])]
        parts += [
            f"**The bot said:** {finding['title']} (`{finding['path']}`, line {finding['line']})",
            finding["failure"],
            f"**Grade:** {grades[name]['verdict']}. {grades[name]['reason']}",
            "**Your answer:** ",
        ]
    return "\n\n".join(parts) + "\n"


def main(argv: Sequence[str] | None = None, *, cases_root: Path = CASES) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("cases", "grades"))
    parser.add_argument("out", type=Path)
    parser.add_argument("--name", default="scored", help="the round's folder, for grades")
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    if args.what == "cases":
        text = cases_sheet(load_split("scored", cases_root))
    else:
        folder = args.results / args.name
        split = json.loads((folder / "round.json").read_text(encoding="utf-8"))["split"]
        text = grades_sheet(
            load_split(split, cases_root), read_reviews(folder), read_grades(folder)
        )
    if args.out.exists():
        raise SystemExit(f"{args.out} already exists and may hold answers.")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
