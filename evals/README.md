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
