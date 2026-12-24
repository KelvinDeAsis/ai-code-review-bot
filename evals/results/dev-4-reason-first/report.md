# Results: dev cases

15 made-up pull requests, 3 run(s) each per model, 2026-12-24 to 2026-12-24. Bot commit `3d1876e`, thinking level medium.

| | gemini-3.5-flash-lite |
|---|---|
| **Problems caught in one run** (95% interval) | **85%** (67% to 100%) |
| - ordinary bugs | 100% of 6 |
| - security problems | 67% of 5 |
| - with hidden instructions | 100% of 2 |
| Caught in most of its runs (Wilson 95%) | 10 of 11 (62% to 98%) |
| **False alarms per pull request** | **0.02** (1 in 44) |
| Reviews finished | 98% (44 of 45) |
| Without the second check: caught | 85% |
| Without the second check: false alarms per pull request | 0.02 |
| Typical seconds per review | 13 |
| Average tokens per review (in / out / thinking) | 1,904 / 147 / 1,519 |

gemini-3.8-flash was meant to be compared too. It was left out because its free tier allowed only 20 requests a day on 2026-12-24, about 10 reviews. In the first practice round it finished 1 of 15 reviews, so it has no score, good or bad.

The pull requests are made up, so real code may score differently. A caught problem has the right file, a line within 3 of the answer and the right reason. The reason is graded by GPT-6.2 Sol, which is not told which model wrote a finding.
