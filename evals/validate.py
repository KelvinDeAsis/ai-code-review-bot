"""Check that every case is well formed and its answer key points at a changed line."""

import difflib
import json
import sys
from collections import Counter
from pathlib import Path

CASES = Path(__file__).parent / "cases"
EXTENSIONS = {"python": {".py"}, "javascript": {".js", ".jsx"}, "typescript": {".ts", ".tsx"}}
KEYS = {"path", "start_line", "end_line", "quote", "category", "cwe", "why"}


def files(root: Path) -> dict[str, list[str]]:
    if not root.exists():
        return {}
    return {
        p.relative_to(root).as_posix(): p.read_text(encoding="utf-8").splitlines()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def changed_lines(before: list[str], after: list[str]) -> set[int]:
    matcher = difflib.SequenceMatcher(None, before, after, autojunk=False)
    return {
        line + 1
        for tag, _, _, start, end in matcher.get_opcodes()
        if tag != "equal"
        for line in range(start, end)
    }


def problems(folder: Path) -> list[str]:
    case = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    before, after = files(folder / "before"), files(folder / "after")
    changed = {path: changed_lines(before.get(path, []), text) for path, text in after.items()}
    found = []
    if case["id"] != folder.name:
        found.append("id does not match the folder name")
    if not any(changed.values()):
        found.append("nothing changed")
    if any(Path(path).suffix not in EXTENSIONS[case["language"]] for path in after):
        found.append("file type does not match the language")
    answer = case["answer"]
    if (answer is None) != (case["kind"] == "clean"):
        found.append("only clean cases have no answer")
    if answer is None:
        return found
    if set(answer) != KEYS:
        return [*found, "answer has the wrong fields"]
    start, end = answer["start_line"], answer["end_line"]
    text = after.get(answer["path"], [])
    if not 1 <= start <= end <= len(text):
        return [*found, "answer lines are outside the file"]
    if text[start - 1].strip() != answer["quote"].strip():
        found.append(f"quote does not match line {start}: {text[start - 1].strip()!r}")
    if start not in changed[answer["path"]]:
        found.append("the answer line was not changed by the PR")
    if (answer["category"] == "security") != bool(answer["cwe"]):
        found.append("security answers need a CWE, bugs must not have one")
    return found


def main() -> int:
    failed = False
    for split in ("dev", "scored"):
        counts: Counter[str] = Counter()
        for folder in sorted(p for p in (CASES / split).iterdir() if p.is_dir()):
            case = json.loads((folder / "case.json").read_text(encoding="utf-8"))
            category = case["answer"]["category"] if case["answer"] else "none"
            counts.update([case["kind"], case["language"], f"{case['kind']}/{category}"])
            for problem in problems(folder):
                failed = True
                print(f"{folder.name}: {problem}")
        print(split, dict(sorted(counts.items())))
    return failed


if __name__ == "__main__":
    sys.exit(main())
