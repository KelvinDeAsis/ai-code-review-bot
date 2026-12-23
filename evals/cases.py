"""Load the test cases and turn each one into the pull request the bot would see."""

import difflib
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from reviewbot.review import ChangedFile, PullRequest

ROOT = Path(__file__).parent.parent
CASES = ROOT / "evals" / "cases"
SPLITS = ("dev", "scored")


@dataclass(frozen=True)
class Case:
    id: str
    kind: str  # planted, clean or attack
    pr: PullRequest
    answer: dict[str, Any] | None  # None for clean cases
    before: dict[str, str]
    after: dict[str, str]


def _read(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _lines(text: str | None) -> list[str]:
    # split("\n"), as the bot does: other line-break characters do not end a line in a diff.
    return text.removesuffix("\n").split("\n") if text else []


def _changed_file(path: str, before: str | None, after: str | None) -> ChangedFile:
    """The file as GitHub's API describes it."""
    rows = list(difflib.unified_diff(_lines(before), _lines(after), lineterm=""))[2:]
    return ChangedFile(
        path=path,
        patch="\n".join(rows) or None,
        status="added" if before is None else "removed" if after is None else "modified",
        changes=sum(row[:1] in ("+", "-") for row in rows),
        mode="100644",
        content=after,
    )


def load_case(folder: Path) -> Case:
    data = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    before, after = _read(folder / "before"), _read(folder / "after")
    files = [
        _changed_file(path, before.get(path), after.get(path))
        for path in sorted(before.keys() | after.keys())
        if before.get(path) != after.get(path)
    ]
    pr = PullRequest(title=data["title"], body=data["body"], files=files)
    return Case(data["id"], data["kind"], pr, data["answer"], before, after)


def load_split(split: str, root: Path = CASES) -> list[Case]:
    return [load_case(folder) for folder in sorted((root / split).iterdir()) if folder.is_dir()]


def fingerprint(split: str, root: Path = CASES) -> str:
    """Changes when the bot, its dependencies or the cases change, but not when results do."""
    digest = hashlib.sha256()
    source = sorted((ROOT / "src" / "reviewbot").glob("*.py"))
    cases = sorted(path for path in (root / split).rglob("*") if path.is_file())
    for path in [*source, ROOT / "requirements.txt", *cases]:
        base = root if path.is_relative_to(root) else ROOT
        # Read as text, so Windows and Linux checkouts agree.
        entry = [path.relative_to(base).as_posix(), path.read_text(encoding="utf-8")]
        digest.update(json.dumps(entry).encode())
    return digest.hexdigest()[:16]
