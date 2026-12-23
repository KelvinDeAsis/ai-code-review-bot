import base64
import json

import httpx
import pytest

from reviewbot.github import GitHubClient


def client(handler):
    return GitHubClient("tok", "o/r", transport=httpx.MockTransport(handler))


def test_list_files_follows_pages():
    pages = []

    def handler(request):
        page = int(request.url.params["page"])
        pages.append(page)
        size = 100 if page < 3 else 1
        return httpx.Response(200, json=[{"filename": f"{page}-{i}.py"} for i in range(size)])

    assert len(client(handler).list_files(5)) == 201
    assert pages == [1, 2, 3]


def test_requests_are_authenticated_and_versioned():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={})

    github = client(handler)
    github.get_pull(5)
    github.create_review(5, {"event": "COMMENT"})
    assert [(r.method, r.url.path) for r in seen] == [
        ("GET", "/repos/o/r/pulls/5"),
        ("POST", "/repos/o/r/pulls/5/reviews"),
    ]
    assert seen[0].headers["authorization"] == "Bearer tok"
    assert seen[0].headers["x-github-api-version"]
    assert json.loads(seen[1].content) == {"event": "COMMENT"}


def test_error_status_raises():
    with pytest.raises(httpx.HTTPStatusError):
        client(lambda request: httpx.Response(422, json={})).create_review(5, {})


def test_tree_maps_paths_to_mode_sha_and_size():
    def handler(request):
        assert request.url.path == "/repos/o/r/git/trees/abc"
        assert request.url.params["recursive"] == "1"
        entry = {"path": "a.py", "mode": "100644", "sha": "s1", "size": 3, "type": "blob"}
        return httpx.Response(200, json={"tree": [entry], "truncated": True})

    assert client(handler).get_tree("abc") == {"a.py": ("100644", "s1", 3)}


def blob(payload):
    return client(lambda request: httpx.Response(200, json=payload)).get_blob("s1")


def test_blob_is_decoded():
    text = "def f():\n    return 'é'\n" * 5
    encoded = base64.encodebytes(text.encode()).decode()
    assert blob({"content": encoded, "encoding": "base64"}) == text


def test_blob_that_is_not_utf8_or_not_base64_is_none():
    latin = base64.b64encode(b"caf\xe9").decode()
    assert blob({"content": latin, "encoding": "base64"}) is None
    assert blob({"content": "x", "encoding": "none"}) is None


def test_comments_are_paginated_created_and_updated():
    seen = []

    def handler(request):
        seen.append((request.method, request.url.path, request.url.params.get("page")))
        if request.method == "GET":
            count = 100 if request.url.params["page"] == "1" else 1
            return httpx.Response(200, json=[{"id": i} for i in range(count)])
        return httpx.Response(200, json={})

    github = client(handler)
    assert len(github.list_comments(5)) == 101
    github.create_comment(5, "hi")
    github.update_comment(9, "bye")
    assert seen == [
        ("GET", "/repos/o/r/issues/5/comments", "1"),
        ("GET", "/repos/o/r/issues/5/comments", "2"),
        ("POST", "/repos/o/r/issues/5/comments", None),
        ("PATCH", "/repos/o/r/issues/comments/9", None),
    ]


def test_compare_asks_for_one_commit_and_returns_the_files():
    def handler(request):
        assert request.url.path == "/repos/o/r/compare/aaa...bbb"
        assert dict(request.url.params) == {"per_page": "1"}
        return httpx.Response(200, json={"files": []})

    assert client(handler).compare("aaa", "bbb") == {"files": []}


def test_review_comments_are_paginated():
    def handler(request):
        assert request.url.path == "/repos/o/r/pulls/5/comments"
        count = 100 if request.url.params["page"] == "1" else 1
        return httpx.Response(200, json=[{"id": i} for i in range(count)])

    assert len(client(handler).list_review_comments(5)) == 101
