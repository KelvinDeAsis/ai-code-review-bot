import pytest
from fakes import FakeModel

from reviewbot import budget
from reviewbot.model import ModelError, request_text
from reviewbot.review import ChangedFile, PullRequest, review


def new_file(name: str, size: int, content: bool = False) -> ChangedFile:
    text = "x = '" + "a" * size + "'"
    return ChangedFile(name, f"@@ -0,0 +1 @@\n+{text}", content=text if content else None)


def function_file(name: str, size: int) -> ChangedFile:
    """A file whose function context is much bigger than its diff."""
    content = "def f():\n    a = 1\n    b = '" + "a" * size + "'\n"
    return ChangedFile(name, "@@ -2 +2 @@\n-    a = 0\n+    a = 1", content=content)


def size(*files: ChangedFile) -> int:
    return len(request_text(PullRequest("t", "", list(files))).encode())


class Counter(FakeModel):
    """Counts tokens as a fixed share of the bytes, or returns scripted totals."""

    def __init__(self, ratio: float = 0.25, totals: list[int] | None = None, error=False):
        super().__init__()
        self.ratio, self.totals, self.fails = ratio, totals, error
        self.counted: list[str] = []

    def count_tokens(self, text: str) -> int:
        self.counted.append(text)
        if self.fails:
            raise ModelError("no count")
        if self.totals:
            return self.totals.pop(0)
        return int(len(text.encode()) * self.ratio)


def run(model, *files):
    result = review(PullRequest("t", "", list(files)), model)
    sent = [f.path for f in model.requests[0].files] if model.requests else []
    return result, sent


def test_small_requests_are_not_counted(monkeypatch):
    files = [new_file("a.py", 100), new_file("b.py", 100)]
    monkeypatch.setattr(budget, "BUDGET", size(*files) / 2)
    model = Counter()
    _, sent = run(model, *files)
    assert sent == ["a.py", "b.py"] and model.counted == []


@pytest.mark.parametrize(("total", "fits"), [(59_999, True), (60_000, True), (60_001, False)])
def test_the_counted_total_must_be_within_the_budget(total, fits):
    files = [new_file("a.py", 75_000), new_file("b.py", 75_000)]
    model = Counter(totals=[total, 30_000])
    result, sent = run(model, *files)
    assert sent == (["a.py", "b.py"] if fits else ["a.py"])
    assert len(model.counted) == (1 if fits else 2)
    assert [path for path, _ in result.unreviewed] == ([] if fits else ["b.py"])


def test_a_big_file_is_left_out_whole_and_a_later_small_one_fits():
    files = [new_file("a.py", 100), new_file("big.py", 300_000), new_file("c.py", 100)]
    result, sent = run(Counter(), *files)
    assert sent == ["a.py", "c.py"]
    assert result.reviewed == ["a.py", "c.py"]
    assert result.unreviewed == [("big.py", "too large for the review budget")]
    assert result.partial


def test_diff_alone_is_used_when_the_functions_do_not_fit():
    model = Counter()
    result, sent = run(model, function_file("a.py", 300_000))
    assert sent == ["a.py"] and model.requests[0].files[0].content is None
    assert not result.partial


def test_counting_failure_falls_back_to_two_bytes_a_token():
    files = [new_file("a.py", 75_000), new_file("b.py", 75_000)]
    model = Counter(error=True)
    result, sent = run(model, *files)
    assert sent == ["a.py"] and len(model.counted) == 1
    assert result.partial


def test_at_most_five_counts_then_the_safe_rule():
    files = [new_file(f"{i}.py", 20_000) for i in range(12)]
    model = Counter(totals=[61_000, 61_000, 61_000, 61_000, 61_000, 1])
    _, sent = run(model, *files)
    assert len(model.counted) <= 5
    assert size(*model.requests[0].files) / 2 <= budget.BUDGET
    assert sent


def test_dense_text_is_trimmed_until_the_count_fits():
    files = [new_file(f"{i}.py", 20_000) for i in range(12)]
    model = Counter(ratio=0.45)
    _, sent = run(model, *files)
    assert 0 < len(sent) < 12
    assert model.count_tokens(request_text(model.requests[0])) <= budget.BUDGET


def test_nothing_fits():
    model = Counter()
    result, sent = run(model, new_file("big.py", 400_000))
    assert sent == [] and not result.completed
    assert "too large" in result.reason
    assert [path for path, _ in result.unreviewed] == ["big.py"]


def test_the_system_prompt_is_counted():
    from reviewbot.model import SYSTEM_PROMPT

    assert request_text(PullRequest("t", "", [])).startswith(SYSTEM_PROMPT)
