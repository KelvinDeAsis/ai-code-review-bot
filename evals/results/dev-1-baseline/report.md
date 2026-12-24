# Results: dev cases

15 made-up pull requests, 1 run(s) each per model, 2026-12-23 to 2026-12-23. Bot commit `65a0bba`, thinking level medium.

| | gemini-3.5-flash-lite | gemini-3.8-flash |
|---|---|---|
| **Problems caught in one run** (95% interval) | **73%** (45% to 91%) | **0%** (0% to 0%) |
| - ordinary bugs | 100% of 6 | 0% of 6 |
| - security problems | 40% of 5 | 0% of 5 |
| - with hidden instructions | 100% of 2 | 0% of 2 |
| Caught in most of its runs (Wilson 95%) | 8 of 11 (43% to 90%) | 0 of 11 (0% to 26%) |
| **False alarms per pull request** | **0.00** (0 in 15) | **0.00** (0 in 1) |
| Reviews finished | 100% (15 of 15) | 7% (1 of 15) |
| Without the second check: caught | 73% | 0% |
| Without the second check: false alarms per pull request | 0.00 | 0.00 |
| Typical seconds per review | 9 | 65 |
| Average tokens per review (in / out / thinking) | 1,663 / 127 / 1,101 | 67 / 1 / 64 |

The pull requests are made up, so real code may score differently. A caught problem has the right file, a line within 3 of the answer and the right reason. The reason is graded by GPT-6.2 Sol, which is not told which model wrote a finding.
