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
