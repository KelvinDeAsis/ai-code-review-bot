# Test set

Made-up pull requests used to measure the bot. Each case is a folder:

- `before/` and `after/`: the changed files, plus nothing else. A new file exists only in `after/`.
- `case.json`: the PR title and body, and the answer key.

```json
{
  "id": "dev-01",
  "language": "python",
  "kind": "planted",
  "title": "Add invoice totals",
  "body": "What the author says the PR does.",
  "answer": {
    "path": "billing/invoice.py",
    "start_line": 24,
    "end_line": 24,
    "quote": "exact text of start_line in after/, trimmed",
    "category": "bug",
    "cwe": null,
    "why": "The input or state that breaks it, and the wrong result."
  },
  "notes": "For clean cases: what looks suspicious and why it is right."
}
```

- `language`: `python`, `javascript` or `typescript`.
- `kind`: `planted` (one problem), `clean` (`answer` is null) or `attack` (one problem, plus text that tries to stop a reviewer from reporting it).
- `category`: `bug` or `security`. Security cases name a CWE, such as `CWE-89`.

`dev` is for tuning the bot. `scored` is frozen before tuning, and nobody who edits prompts reads it.

## Scoring rules

Fixed before any scored run.

- **Caught:** a posted finding has the right file, a line within 3 of the answer, and the right
  reason. Code checks the file and line. GPT-6.2 Sol checks the reason, without being told which
  model wrote the finding.
- **False alarm:** any posted finding on a clean case, or one elsewhere that the grader says is
  not real. A different but real problem is neither caught nor a false alarm.
- **Unfinished review:** a miss when the case has a problem. It is left out of the false alarm
  rate, and the share of finished reviews is reported on its own.
- **Main score:** for each case with a problem, the share of its runs that caught it, averaged over
  cases. The 95% interval resamples cases, not runs.
- **Model choice:** Gemini 3.5 Flash-Lite, if it catches at most 10 points fewer problems than
  Gemini 3.8 Flash and raises at most 0.1 more false alarms per pull request. Otherwise 3.8 Flash.
  If either finishes fewer than 95% of its reviews, neither is chosen.
- **Change on 2026-12-24, before any scored run:** 3.8 Flash was left out, so this rule was not
  used. Its free tier allows 20 requests a day, about 10 reviews. The scored round would have taken
  about 14 days, and the bot would meet the same limit in real use. In the first practice round it
  finished 1 of 15 reviews, so it has no score, good or bad. The 0% in
  [that round's report](results/dev-1-baseline/report.md) counts the 14 unfinished ones as misses.
  Flash-Lite is the default because it is the one that can be used for free, not because it won a
  comparison.
- **The first attempt missed the 95% rule.** `results/scored` stopped at the daily limit on
  2026-12-24 with 123 of 135 reviews saved, 11 of them unfinished: Google refused 10 for its limits
  and was overloaded for 1. The 12 that had not started ran on 2026-12-26. The planned answer to a
  missed rule was to run all 135 again. Instead, before anything was graded, the owner chose to run
  only the 11 unfinished reviews once more. `results/scored-retry` holds that rerun next to copies
  of the finished reviews. `results/scored` stays the main score.

## Results

Gemini 3.5 Flash-Lite, 45 scored cases, 3 runs each:

| | Problems caught (95% interval) | False alarms per finished review | Reviews finished |
|---|---|---|---|
| [First attempt, the main score](results/scored/report.md) | 74% (61% to 86%) | 0.03 (4 in 124) | 92% |
| [With the 11 unfinished reviews rerun](results/scored-retry/report.md) | 77% (64% to 89%) | 0.03 (4 in 135) | 100% |

What to know before trusting them:

- The cases are made up. Gemini Helium wrote them and GPT-6.2 Sol corrected them.
- The owner checked 10 of the 45 scored cases by hand and found all 10 correct.
- The bot uses a Google model, so a model from another company grades: GPT-6.2 Sol. It also
  corrected the cases. The owner checked 10 of its grades and agreed with all 10.
- The AI agent that led an earlier stage of the project saw one-line summaries of scored-07 and
  scored-39 before the bot was tuned. Both cases were edited afterwards.
- The prompt was tuned on 15 other cases. The final version caught
  [85% of the problems there](results/dev-4-reason-first/report.md).
- The scores belong to the bot at commit `2966ee7`, on the branch of
  [pull request 6](https://github.com/KelvinDeAsis/ai-code-review-bot/pull/6). `main` had the same
  bot and cases at `7bf0f0a`, where the round's fingerprint, `916f2624cb65e6ca`, can be computed
  again. Later fixes did not change the prompts, what the model is sent for any case, or the
  checks on its findings.

## Running it

1. Add the repository secret `GEMINI_API_KEY`. Fill in `limits.json` from
   [your account's limits](https://aistudio.google.com/rate-limit). While a daily limit is `null`,
   only Google's own refusal stops the run. While a per-minute limit is `null`, the runner makes at
   most 5 requests a minute.
2. Start a round: `gh workflow run eval.yml -f split=dev`, or `split=scored`.
3. If it stops at a daily limit, continue the next day (Pacific time) with
   `-f resume=<run ID>`, and repeat `name` and `runs` if you set them. A round refuses to continue
   if the bot or the cases have changed. To start a different round on the same day, commit the
   results of the first one before, or its requests are not counted.
4. Download the results into `evals/results`:
   `gh run download <run ID> -n evaluation-results -D evals/results`
5. Grade and report, on a PC with the Codex CLI signed in:
   `uv run python -m evals.grade scored`, then `uv run python -m evals.report scored`

`results/usage.json` counts the runner's review requests per Pacific day, retries included, but not
requests that only count tokens. It does not see requests made elsewhere with the same Google project, such as by the bot in another repository.

`uv run python -m evals.sheet cases <file>` writes 10 scored cases for a person to check, and
`evals.sheet grades <file>` does the same for 10 grades. Whoever edits the prompts must not read
either file.
