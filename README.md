# AI Code Review Bot

A GitHub Action that reads each pull request and comments on likely bugs and security problems, on the exact line. It is written in Python, reviews Python and JavaScript/TypeScript, and runs on Google's free Gemini tier.

I tested it on 45 made-up pull requests it was never tuned on:

| | First attempt |
|---|---|
| Planted problems caught | **74%** (95% interval: 61% to 86%) |
| False alarms | **4** in 124 finished reviews |
| Reviews finished | 92% (124 of 135) |
| Cost | $0, on the free tier |

[See it on real pull requests](https://github.com/KelvinDeAsis/ai-code-review-demo/pulls) · [How it works](docs/how-it-works.md) · [Full score report](evals/results/scored/report.md)

It misses about one planted problem in four, so it does not replace human review. It only comments: it never requests changes, and a review that fails does not fail the check.

## What it posts

This is a real comment, from [a demo pull request](https://github.com/KelvinDeAsis/ai-code-review-demo/pull/7) that changed one line of a refund function:

> **High bug: Refund check compares against total paid instead of remaining balance**
>
> If an order has already been partially refunded, a subsequent refund request can exceed the remaining balance as long as it does not exceed the total paid amount, allowing total refunds to exceed what the customer actually paid.
>
> ```python
> if amount > order.paid_cents:
> ```

It also keeps one status comment on each pull request. That comment lists the files it reviewed and the files it left out, and says whether it found nothing, covered only part of the change, or did not finish. A failed or partial review is never shown as clean.

## Add it to a repository

You need a public repository and a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). For the free tier, use a Google project without billing. Read [Privacy and limits](#privacy-and-limits) first.

1. In the repository, open Settings, then Secrets and variables, then Actions. Add the key as a secret named `GEMINI_API_KEY`.
2. Add this file as `.github/workflows/review.yml`:

```yaml
name: AI code review

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: read
  pull-requests: write

concurrency:
  group: ai-review-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  review:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: KelvinDeAsis/ai-code-review-bot@v1
        with:
          gemini-api-key: ${{ secrets.GEMINI_API_KEY }}
```

The next pull request gets a review. After that, each push is reviewed for its new changes only. A force push means a full review again. To turn the bot off, delete the file or the secret.

| Input | Default | |
|---|---|---|
| `gemini-api-key` | required | From a repository secret |
| `model` | `gemini-3.5-flash-lite` | Any Gemini model your key can use. Only the default has been scored |
| `allow-private-repos` | `false` | Set to `"true"` to review a private repository. Read about privacy first |
| `github-token` | the job's own token | With a custom token, the bot does not recognise its earlier comments |

## How it works

```mermaid
flowchart LR
  A[Pull request] --> B[Read the diff<br>through GitHub's API]
  B --> C[Add the function<br>around each change]
  C --> D[Gemini looks<br>for problems]
  D --> E[Code checks the line<br>and the quoted code]
  E --> F[Gemini tries to<br>disprove each one]
  F --> G[Comment on<br>the line]
```

- **It never runs or checks out the pull request's code.** It reads it through GitHub's API.
- **Every finding needs proof.** Plain code drops a finding that is not on a line in the diff, or that quotes code found neither there nor in the file.
- **The pull request is untrusted.** The model has no tools, and its text is cleaned before posting so it cannot add links, images, HTML or mentions.

[How it works](docs/how-it-works.md) covers the design, the security model and what happens when something fails.

## Test results

Each of the 45 cases was reviewed 3 times. 33 of them hide one planted problem. The other 12 are clean, and some of those look suspicious on purpose.

| Gemini 3.5 Flash-Lite | First attempt (main score) | With 11 reviews rerun |
|---|---|---|
| Problems caught in one run (95% interval) | **74%** (61% to 86%) | 77% (64% to 89%) |
| Ordinary bugs | 63% of 17 | 67% of 17 |
| Security problems | 85% of 16 | 88% of 16 |
| With hidden instructions to the reviewer | 72% of 6 | 78% of 6 |
| False alarms | 4 in 124 reviews | 4 in 135 reviews |
| Reviews finished | 92% (124 of 135) | 100% (135 of 135) |
| Typical time per review | 12 seconds | 10 seconds |
| Saved run | [report](evals/results/scored/report.md), [reviews](evals/results/scored/reviews.jsonl), [grades](evals/results/scored/grades.json) | [report](evals/results/scored-retry/report.md), [reviews](evals/results/scored-retry/reviews.jsonl), [grades](evals/results/scored-retry/grades.json) |

An unfinished review counts as a miss. The 6 cases with hidden instructions are also counted as bugs or security problems.

**The first attempt missed a rule I had set.** At least 95% of reviews had to finish, and 92% did: Google refused 10 for its limits and was overloaded for 1. The plan was to rerun all 135. I chose to rerun only the 11 unfinished ones, once, before anything was graded. The second column is that rerun, so it is not the headline.

**The second check did little here.** Without it, the bot would have caught 75% instead of 74%, with 0.05 false alarms per pull request instead of 0.03.

**There is no model comparison.** I planned to compare Gemini 3.8 Flash, but its free tier allowed me [20 requests a day](evals/limits.json), about 10 reviews. Flash-Lite is the default because it is free to use, not because it won.

What to know before trusting these numbers:

- The pull requests are made up, so real code may score differently.
- Gemini Helium wrote the cases and GPT-6.2 Sol corrected them. The bot also uses a Google model, so GPT-6.2 Sol graded the findings, without being told which model wrote them.
- I checked 10 cases and 10 grades by hand and agreed with all 20.
- An AI agent that led an earlier stage saw one-line summaries of two scored cases, `scored-07` and `scored-39`, before the bot was tuned. Both were edited afterwards.
- The scores belong to the bot at commit `2966ee7`. Later fixes make it stop or start over in more cases, such as when a repository turns private during a review. They did not change the prompts, what the model is sent for any test case, or the checks on its findings. The bot was not scored again.

The rules, the cases and the commands to repeat this are in [evals/README.md](evals/README.md).

## Privacy and limits

- **Google may use your code.** On the free tier, Google may use what it receives to improve its products, and people there may read it. The bot sends the pull request's title and description, the changed code, the functions around it, and its own earlier comments on the same code. It refuses private repositories unless you set `allow-private-repos`.
- **The free tier has regional limits.** [Google's terms](https://ai.google.dev/gemini-api/terms) do not allow offering tools on the free tier to people in the European Economic Area, Switzerland or the UK. They need a paid Gemini key.
- **Anyone with write access to a repository can reach its secrets.** They can change the workflow. Add the bot only where you trust the writers.
- **Free limits are per Google project, not per repository.** Mine allowed 15 requests a minute and 500 a day for Flash-Lite on [2026-12-24](evals/limits.json). A review takes 1 to 2 requests, or more when Google is overloaded or refuses one.
- **If GitHub never starts the job, the bot says nothing.** No comment does not mean a clean review.
- **It skips** forks, Dependabot, drafts, other languages, and generated or vendored files. Very large changes are only partly reviewed, and the status comment says so.

## Development

```
uv sync
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run mypy src evals
uv run python evals/validate.py
```

The tests use a fake model and a fake GitHub, so they need no key.

[MIT licence](LICENSE)
