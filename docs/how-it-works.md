# How it works

What happens between opening a pull request and seeing a comment, and why each step is there. For the scores, see the [README](../README.md#test-results).

## One review, step by step

1. **Decide whether to run.** Drafts, forks and Dependabot are skipped, and so are private repositories unless the owner allows them. This happens before any code is read, and the bot checks again right before it sends anything to Google that the repository has not become private. The job summary gives the reason.
2. **Read the change.** The bot asks GitHub's API for the changed files. It never checks out or runs the pull request's code.
3. **Pick the range.** The first review covers the whole pull request. Later ones cover only what changed since the last complete review, whose commit is stored in the status comment. Everything is reviewed again after a force push, when the pull request targets another branch, or when 300 or more files changed.
4. **Filter.** It keeps `.py`, `.js`, `.jsx`, `.ts` and `.tsx`, and drops generated and vendored files, symbolic links and submodules. It decides by path and git mode only. A "DO NOT EDIT" header is ignored, because an author could add one to hide code.
5. **Add context.** Many bugs are only visible a few lines away from the change. Tree-sitter finds the function around each changed line and the model sees it too. Functions over 200 lines, files over 1 MB and code that does not parse are reviewed from the diff alone.
6. **Fit the budget.** The first request holds at most 60,000 tokens. Files that do not fit are listed, and the review is marked as partial.
7. **Find.** Gemini returns findings in a fixed JSON format: file, line, category, severity, how it fails, and the line of code it is about.
8. **Check the evidence.** Plain code, not a model, drops a finding when its line is not in the diff, when it does not say how the code fails, or when the code it quotes is in neither the file nor the diff.
9. **Try to disprove it.** A second Gemini request gets the remaining findings and argues against each one. Only those it keeps are posted. It also spots findings that repeat an earlier comment. This request is skipped when nothing is left to check.
10. **Post.** If a newer commit arrived or the base branch changed in the meantime, nothing is posted. Otherwise the bot posts one review with a comment on each line and updates its status comment. If GitHub rejects the review, the findings go in the status comment instead.

## What the status comment can say

| Status | Meaning |
|---|---|
| Possible problems found | At least one finding was posted |
| No problems found | Every supported file was reviewed and nothing was found. On a later push it says "in the changes since" and the commit |
| No findings could be posted | The model reported something, but it failed the evidence check |
| Partly reviewed | Some files were not covered. The first 20 are listed |
| The review did not finish | Something failed, with the reason |
| No supported files to review | No change to a file the bot reads |

Only a complete review moves the stored commit forward. After a partial or failed review, the next push covers those changes again. The job stays green when a review fails, so it does not block a merge. A job that never starts, runs out of time or cannot install its packages can still show as failed.

## Security and limits

A pull request can be written by someone who wants to fool the reviewer, so everything in it is treated as hostile.

| Risk | What limits it |
|---|---|
| Text in the pull request gives the model instructions | It is sent as data, between markers carrying a random token its author cannot guess. The model has no tools, so the worst result is a missed bug or a wrong comment. 6 scored cases test this |
| The model's text carries links, images, HTML or mentions | It is cleaned before posting. Code goes in a fence longer than any backtick run inside it |
| Someone fakes the bot's status comment to skip a review | Only a comment written by `github-actions[bot]` counts, and its commit must be an ancestor of the current one, against the same base branch |
| The pull request's code runs with the secret | It is never checked out. The Action runs from its own folder |
| A dependency is replaced | Every Python package is checked against a locked hash on each run, and other Actions are pinned to a commit |
| The key leaks through an error | Errors never show a request header. If Gemini sends an unexpected error, its text is shown with the key removed |

What it cannot protect against:

- If a repository turns private in the seconds after the last check, that review still goes to Google.
- Anyone with write access can edit the workflow and read the secret. That is how GitHub works.
- The evidence check proves that the quoted code exists, not that the finding is right.
- The second check can drop a real bug.
- Changing a pull request's base branch does not start a review. The next push does, and it covers everything.
- The bot reviews changed lines. Renaming `notes.txt` to `notes.py` changes none, so its old content is not reviewed.
- The second request also carries the findings and the earlier comments they may repeat, so it can go over 60,000 tokens. The first answer is capped at 16,000 tokens, which limits how far.

## Why it is built this way

- **Bugs and security only.** Style comments teach people to ignore review bots.
- **Two requests, not an agent.** One finds and one disproves. That keeps a review at about 12 seconds and within a free quota.
- **A frozen test set.** The 45 scored cases were committed before the prompts were tuned on 15 others. The [scoring rules](../evals/README.md#scoring-rules) were written before the scored run, and the exceptions are listed there.

## Where things are

| Path | |
|---|---|
| `action.yml` | Installs the locked dependencies and starts the bot |
| `src/reviewbot/__main__.py` | The whole run, from the GitHub event to the status comment |
| `src/reviewbot/review.py` | The review itself. It never talks to GitHub, so tests and the evaluation use the same code |
| `src/reviewbot/diff.py`, `context.py`, `budget.py`, `filters.py` | What to show the model |
| `src/reviewbot/model.py` | The prompts and the Gemini requests |
| `src/reviewbot/evidence.py` | The evidence check |
| `src/reviewbot/post.py` | Cleaning and wording |
| `evals/` | Test cases, runner, grader, report and saved results |
