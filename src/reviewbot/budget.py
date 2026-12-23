"""Choose which files fit in one request."""

from dataclasses import replace
from typing import TYPE_CHECKING

from reviewbot.model import ModelError, request_text

if TYPE_CHECKING:
    from reviewbot.review import ChangedFile, ModelClient, PullRequest

BUDGET = 60_000  # input tokens for the whole request, system prompt included
SAFE_RATIO = 1 / 2  # tokens per byte: assumed when the request cannot be counted
FIRST_GUESS = 1 / 3.5
MAX_COUNTS = 5


def _size(pr: "PullRequest") -> int:
    return len(request_text(pr).encode())


def fit(pr: "PullRequest", model_client: "ModelClient") -> list["ChangedFile"]:
    """The files to send, in PR order. A file is sent with its functions, as a diff, or not."""
    base = _size(replace(pr, files=[]))

    def cost(file: "ChangedFile") -> int:
        return _size(replace(pr, files=[file])) - base

    options = []
    for file in pr.files:
        diff_only = replace(file, content=None)
        options.append([(file, cost(file)), (diff_only, cost(diff_only))])

    def pick(ratio: float) -> tuple[list["ChangedFile"], int]:
        chosen: list[ChangedFile] = []
        total = base
        for variants in options:
            for file, size in variants:
                if (total + size) * ratio <= BUDGET:
                    chosen.append(file)
                    total += size
                    break
        return chosen, total

    chosen, _ = pick(SAFE_RATIO)
    if chosen == pr.files:
        return chosen  # everything fits even at the safe ratio: no need to count

    ratio = FIRST_GUESS
    for _ in range(MAX_COUNTS):
        chosen, total = pick(ratio)
        if not chosen:
            return []
        try:
            tokens = model_client.count_tokens(request_text(replace(pr, files=chosen)))
        except ModelError:
            break
        if tokens <= BUDGET:
            return chosen
        ratio = tokens / total  # higher than before, so the next pick is smaller
    return pick(SAFE_RATIO)[0]
