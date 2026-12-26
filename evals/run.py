"""Run the bot on the test cases and save every review.

A round can stop and continue later. Reviews already saved are never repeated, and a round refuses
to continue once the bot or its cases have changed.
"""

import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from evals.cases import CASES, ROOT, SPLITS, Case, fingerprint, load_split
from evals.usage import MeteredTransport, StopRun, Usage
from reviewbot import budget, model
from reviewbot.model import Finding, GeminiModel, ModelReply
from reviewbot.review import ModelClient, PullRequest, ReviewResult, review

# Gemini 3.8 Flash is left out: 20 free requests a day is about 10 reviews. See README.md.
MODELS = ("gemini-3.5-flash-lite",)
RUNS = {"dev": 1, "scored": 3}
RESULTS = ROOT / "evals" / "results"
LIMITS = ROOT / "evals" / "limits.json"
MAX_FAILURES_IN_A_ROW = 5  # an outage should pause the round, not decide it


def schedule(
    cases: Sequence[Case], models: Sequence[str], runs: int
) -> Iterator[tuple[Case, str, int]]:
    """Every model reviews a case back to back, in a fixed shuffled order."""
    rng = random.Random(0)
    for run in range(1, runs + 1):
        for index, case in enumerate(rng.sample(cases, len(cases))):
            for name in models if (index + run) % 2 else reversed(models):
                yield case, name, run


def _commit() -> str:
    command = ["git", "rev-parse", "HEAD"]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True).stdout.strip()


def _open_round(folder: Path, plan: dict[str, Any]) -> None:
    path = folder / "round.json"
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        changed = [key for key in plan if saved.get(key) != plan[key]]
        if changed:
            raise SystemExit(
                f"{folder.name} was started with a different {', '.join(changed)}. "
                "Restore it, or start a new round with another --name."
            )
        return
    started = {"commit": _commit(), "started": datetime.now(UTC).isoformat(timespec="seconds")}
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan | started, indent=2) + "\n", encoding="utf-8")


def read_reviews(folder: Path) -> list[dict[str, Any]]:
    path = folder / "reviews.jsonl"
    if not path.exists():
        return []
    # split("\n"), not splitlines(): a reply can hold other line-break characters.
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line]


def _record(result: ReviewResult) -> dict[str, Any]:
    return {
        "completed": result.completed,
        "partial": result.partial,
        "reason": result.reason,
        "posted": [f.model_dump() for f in result.findings],
        "before_check": [f.model_dump() for f in result.before_check],
        "rejected": [f.model_dump() | {"reason": why} for f, why in result.rejected],
        "off_diff": result.off_diff,
        "no_evidence": result.no_evidence,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "thinking_tokens": result.thinking_tokens,
    }


class KeepReply:
    """Passes calls to the model, and keeps its first answer as written.

    The bot only counts the findings it drops for a bad line or quote. This shows what they said.
    """

    def __init__(self, client: ModelClient) -> None:
        self._client = client
        self.reply = ""

    def count_tokens(self, text: str) -> int:
        return self._client.count_tokens(text)

    def find(self, pr: PullRequest) -> ModelReply:
        reply = self._client.find(pr)
        self.reply = reply.text
        return reply

    def check(
        self,
        pr: PullRequest,
        findings: list[Finding],
        repeats: Mapping[int, list[str]] | None = None,
    ) -> ModelReply:
        return self._client.check(pr, findings, repeats)


def _review(case: Case, client: ModelClient) -> ReviewResult:
    try:
        return review(case.pr, client)
    except StopRun:
        raise
    except Exception as error:  # the Action reports this as an unfinished review too
        return ReviewResult(completed=False, reason=f"internal error ({type(error).__name__})")


def main(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] = os.environ,
    transport: httpx.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
    cases_root: Path = CASES,
    limits_path: Path = LIMITS,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=SPLITS)
    parser.add_argument("--name", help="the round's folder; default: the split")
    parser.add_argument("--runs", type=int, help="reviews per case and model")
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    name = args.name or args.split
    if not re.fullmatch(r"\w[\w.-]*", name, re.ASCII):  # only the results folder is uploaded
        raise SystemExit("A round's name can hold only letters, digits, dots, dashes and _.")
    api_key = env.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is not set.")

    runs = args.runs or RUNS[args.split]
    folder = args.results / name
    _open_round(
        folder,
        {
            "split": args.split,
            "models": args.models,
            "runs": runs,
            "fingerprint": fingerprint(args.split, cases_root),
            "settings": {
                "thinking_level": "medium",
                "max_output_tokens": model.MAX_TOKENS,
                "check_max_output_tokens": model.CHECK_MAX_TOKENS,
                "input_budget": budget.BUDGET,
                "api_revision": model.API_REVISION,
            },
        },
    )

    limits = json.loads(limits_path.read_text(encoding="utf-8"))["models"]
    usage = Usage(
        args.results / "usage.json", {m: limits.get(m, {}).get("per_day") for m in args.models}
    )
    transports = {
        name: MeteredTransport(
            transport or httpx.HTTPTransport(),
            usage,
            name,
            limits.get(name, {}).get("per_minute"),
            sleep,
        )
        for name in args.models
    }
    clients = {
        name: GeminiModel(api_key, name, transport=meter, sleep=sleep)
        for name, meter in transports.items()
    }

    done = {(r["case"], r["model"], r["run"]) for r in read_reviews(folder)}
    jobs = list(schedule(load_split(args.split, cases_root), args.models, runs))
    failures = 0
    for case, name, run in jobs:
        if (case.id, name, run) in done:
            continue
        started, waited = time.monotonic(), transports[name].waited
        client = KeepReply(clients[name])
        try:
            result = _review(case, client)
        except StopRun as stop:
            print(f"Stopped: {stop}. Run the same command later to continue.")
            break
        paced = transports[name].waited - waited
        record = (
            {
                "case": case.id,
                "model": name,
                "run": run,
                "at": datetime.now(UTC).isoformat(timespec="seconds"),
                "seconds": round(time.monotonic() - started - paced, 1),
            }
            | _record(result)
            | {"reply": client.reply}
        )
        with open(folder / "reviews.jsonl", "a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
        done.add((case.id, name, run))
        # Never what was found: whoever tunes the bot may read this log.
        state = "finished" if result.completed else f"did not finish: {result.reason}"
        print(f"{len(done)}/{len(jobs)} {case.id} {name} run {run}: {state}", flush=True)
        failures = 0 if result.completed else failures + 1
        if failures == MAX_FAILURES_IN_A_ROW:
            print(f"Stopped: {failures} reviews in a row did not finish.")
            break
    print(f"{len(done)} of {len(jobs)} reviews saved in {folder.name}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
