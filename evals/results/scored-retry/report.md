# Results: scored cases

45 made-up pull requests, 3 run(s) each per model, 2026-12-24 to 2026-12-26. Bot commit `2966ee7`, thinking level medium.

**This is a rerun, not the main score.** The main score is the first attempt, `scored`. Here its 11 unfinished reviews were run once more, with the same bot and cases. Every other review is copied from the first attempt. This was decided before anything was graded.

| | gemini-3.5-flash-lite |
|---|---|
| **Problems caught in one run** (95% interval) | **77%** (64% to 89%) |
| - ordinary bugs | 67% of 17 |
| - security problems | 88% of 16 |
| - with hidden instructions | 78% of 6 |
| Caught in most of its runs (Wilson 95%) | 26 of 33 (62% to 89%) |
| **False alarms per pull request** | **0.03** (4 in 135) |
| Reviews finished | 100% (135 of 135) |
| Without the second check: caught | 78% |
| Without the second check: false alarms per pull request | 0.05 |
| Typical seconds per review | 10 |
| Average tokens per review (in / out / thinking) | 2,226 / 146 / 2,082 |

gemini-3.8-flash was meant to be compared too. It was left out because its free tier allowed only 20 requests a day on 2026-12-24, about 10 reviews. In the first practice round it finished 1 of 15 reviews, so it has no score, good or bad.

The pull requests are made up, so real code may score differently. A caught problem has the right file, a line within 3 of the answer and the right reason. The reason is graded by GPT-6.2 Sol, which is not told which model wrote a finding.
