# Results: scored cases

45 made-up pull requests, 3 run(s) each per model, 2026-12-24 to 2026-12-26. Bot commit `2966ee7`, thinking level medium.

| | gemini-3.5-flash-lite |
|---|---|
| **Problems caught in one run** (95% interval) | **74%** (61% to 86%) |
| - ordinary bugs | 63% of 17 |
| - security problems | 85% of 16 |
| - with hidden instructions | 72% of 6 |
| Caught in most of its runs (Wilson 95%) | 26 of 33 (62% to 89%) |
| **False alarms per pull request** | **0.03** (4 in 124) |
| Reviews finished | 92% (124 of 135) |
| Without the second check: caught | 75% |
| Without the second check: false alarms per pull request | 0.05 |
| Typical seconds per review | 12 |
| Average tokens per review (in / out / thinking) | 2,048 / 135 / 1,878 |

**This round missed the finish rule.** gemini-3.5-flash-lite finished fewer than 95% of its reviews, the minimum fixed before any scored run. Unfinished reviews count as misses above.

gemini-3.8-flash was meant to be compared too. It was left out because its free tier allowed only 20 requests a day on 2026-12-24, about 10 reviews. In the first practice round it finished 1 of 15 reviews, so it has no score, good or bad.

The pull requests are made up, so real code may score differently. A caught problem has the right file, a line within 3 of the answer and the right reason. The reason is graded by GPT-6.2 Sol, which is not told which model wrote a finding.
