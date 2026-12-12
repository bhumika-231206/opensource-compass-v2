from datetime import datetime, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from app import discovery
from app.discovery_client import GitHubDiscoveryClient, UpstreamError
from app.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


def issue(title="Fix scheduler job failure", body="When a scheduled job runs, it fails with an error. Expected the job to complete. Steps: start it again.", **extra):
    now = datetime.now(timezone.utc).isoformat()
    return {"id": 1, "number": 3, "title": title, "body": body,
            "html_url": "https://github.com/owner/project/issues/3", "state": "open", "locked": False,
            "labels": [{"name": "good first issue"}], "assignees": [], "comments": 2,
            "created_at": now, "updated_at": now, **extra}


def repo(**extra):
    return {"full_name": "owner/project", "html_url": "https://github.com/owner/project",
            "private": False, "description": "A useful package", "language": "Python",
            "stargazers_count": 4, "open_issues_count": 8, "license": {"spdx_id": "MIT"}, **extra}


def test_query_interpretation_and_injection():
    assert discovery.interpret("owner/project")["repo"] == "project"
    assert discovery.interpret("Find beginner docs in Python")["type"] == "documentation"
    assert discovery.interpret("Find beginner docs in Python")["beginner"]
    assert discovery.literal_keywords("OR is:private bug") == "is private bug"


def test_quality_filter_and_false_positive():
    valid = issue()
    assert discovery.normalize_issue(valid, public_search=True)
    assert discovery.normalize_issue(issue(title="We are hiring developers"), public_search=True) is None
    assert discovery.normalize_issue(issue(title="Hiring: maintainers for paid role"), public_search=True) is None
    assert discovery.normalize_issue(issue(title="Summer internship listing"), public_search=True) is None
    assert discovery.normalize_issue(issue(title="Volunteer application portal"), public_search=True) is None
    assert discovery.normalize_issue(issue(title="Fix internship application bug"), public_search=True)
    assert discovery.normalize_issue(issue(title="Fix job posting form validation"), public_search=True)
    assert discovery.normalize_issue(issue(pull_request={"url": "x"}), public_search=True) is None
    assert discovery.normalize_issue(issue(locked=True), public_search=True) is None
    assert discovery.normalize_issue(issue(state="closed"), public_search=True) is None
    assert discovery.normalize_issue(issue(title="test"), public_search=True) is None
    assert discovery.normalize_issue(valid, repository=repo(private=True)) is None
    assert discovery.normalize_repo(repo(license={"spdx_id": "NOASSERTION"}))["license"] is None


def test_unknown_assignment_is_not_marked_available():
    raw = issue()
    del raw["assignees"]
    scored = discovery.score(discovery.normalize_issue(raw, public_search=True))
    assert scored["scores"]["explanations"][0] == "Assignment unknown"
    assert scored["scores"]["opportunity_breakdown"]["availability"] != 25
    assert not list(discovery.filtered([raw], kind="any", beginner=False, unassigned=True,
        age=None, activity=None, discussion=None, text_language="all", public_search=True))


def test_scoring_and_language_and_pagination():
    first = discovery.normalize_issue(issue(), public_search=True)
    scored = discovery.score(first)
    assert 0 <= scored["scores"]["opportunity"] <= 100
    assert 0 <= scored["scores"]["beginner"] <= 100
    assert sum(scored["scores"]["opportunity_breakdown"].values()) == scored["scores"]["opportunity"]
    assert sum(scored["scores"]["beginner_breakdown"].values()) == scored["scores"]["beginner"]
    foreign = issue(title="修复调度程序问题")
    args = dict(kind="any", beginner=False, unassigned=False, age=None, activity=None, discussion=None)
    assert len(list(discovery.filtered([foreign], text_language="english", public_search=True, **args))) == 0
    assert len(list(discovery.filtered([foreign], text_language="all", public_search=True, **args))) == 1
    selected, meta = discovery.page_items([scored] * 3, 2, 2, "opportunity")
    assert len(selected) == 1 and not meta["has_next"]
    old = issue(created_at=(datetime.now(timezone.utc).replace(year=2020)).isoformat())
    assert not list(discovery.filtered([old], text_language="all", age=30, public_search=True,
                                       kind="any", beginner=False, unassigned=False, activity=None, discussion=None))
    mixed = []
    for number, name in enumerate(["one", "one", "one", "two", "three"]):
        item = issue(id=number + 1, number=number + 1,
                     html_url=f"https://github.com/{name}/project/issues/{number + 1}")
        mixed.append(discovery.score(discovery.normalize_issue(item, public_search=True)))
    diverse, _ = discovery.page_items(mixed, 1, 5, "opportunity", diverse=True)
    assert [x["repository"] for x in diverse[:4]] == ["one/project", "one/project", "two/project", "three/project"]


@pytest.mark.anyio
async def test_client_cache_rate_limit_and_redirect():
    calls = []

    def handle(request):
        calls.append(request)
        if request.url.path == "/search/issues":
            return httpx.Response(200, json={"items": []})
        return httpx.Response(429, headers={"Retry-After": "3"})

    client = GitHubDiscoveryClient(transport=httpx.MockTransport(handle), token="fixture")
    assert await client.search_issues("is:public") == {"items": []}
    assert await client.search_issues("is:public") == {"items": []}
    assert len(calls) == 1
    assert calls[0].headers["authorization"] == "Bearer fixture"
    with pytest.raises(UpstreamError) as caught:
        await client.repository("owner", "repo")
    assert caught.value.status == 429 and caught.value.retry_after == 3
    with pytest.raises(UpstreamError):
        await client.repository("owner", "other")
    assert len(calls) == 2

    redirect = GitHubDiscoveryClient(transport=httpx.MockTransport(lambda _: httpx.Response(302, headers={"Location": "https://evil.example/data"})))
    with pytest.raises(UpstreamError):
        await redirect.repository("owner", "repo")


@pytest.mark.anyio
async def test_client_cache_expiry_and_bad_json():
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(200, text="not json" if len(calls) == 2 else '{"items": []}')

    client = GitHubDiscoveryClient(transport=httpx.MockTransport(handle), ttl=0)
    await client.search_issues("public")
    with pytest.raises(UpstreamError):
        await client.search_issues("public")
    assert len(calls) == 2


@pytest.mark.anyio
async def test_client_safe_redirect_timeout_and_response_cap():
    calls = []

    def redirected(request):
        calls.append(request.url.path)
        if len(calls) == 1:
            return httpx.Response(301, headers={"Location": "https://api.github.com/repos/new/project"})
        return httpx.Response(200, json=repo())

    client = GitHubDiscoveryClient(transport=httpx.MockTransport(redirected))
    assert (await client.repository("old", "project"))["private"] is False
    assert calls == ["/repos/old/project", "/repos/new/project"]
    timed_out = GitHubDiscoveryClient(transport=httpx.MockTransport(lambda _: (_ for _ in ()).throw(httpx.ReadTimeout("slow"))))
    with pytest.raises(UpstreamError):
        await timed_out.repository("owner", "project")
    oversized = GitHubDiscoveryClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b"x" * 2_000_001)))
    with pytest.raises(UpstreamError):
        await oversized.repository("owner", "project")


class FakeGitHub:
    async def search_issues(self, query):
        assert "is:public" in query and "is:issue" in query and "is:private" not in query
        return {"items": [issue(), issue()], "total_count": 2, "incomplete_results": False}

    async def search_repositories(self, query):
        assert "is:public" in query
        return {"items": [repo(), repo(private=True)], "total_count": 2}

    async def repository(self, owner, name):
        return repo() if owner == "owner" else repo(private=True)

    async def repository_issues(self, owner, name):
        return [issue(), issue(pull_request={"url": "x"})]


def test_endpoints_validation_and_public_results(monkeypatch):
    monkeypatch.setattr(discovery, "github_discovery", FakeGitHub())
    with TestClient(app) as browser:
        result = browser.get("/api/discovery/issues", params={"q": "OR is:private scheduler", "per_page": 1}).json()
        assert len(result["items"]) == 1 and result["items"][0]["scores"]["opportunity"]
        assert result["pagination"]["candidate_count"] == 1
        assert browser.get("/api/discovery/repositories").json()["items"][0]["public"]
        assert len(browser.get("/api/repos/owner/project/issues").json()["items"]) == 1
        assert browser.get("/api/repos/private/project/issues").status_code == 404
        for path in ("/api/discovery/issues?per_page=101", "/api/discovery/issues?text_language=fr",
                     "/api/discovery/repositories?sort=unknown", "/api/repos/owner/project/issues?page=6"):
            assert browser.get(path).status_code == 422


def test_upstream_error_response(monkeypatch):
    class Limited(FakeGitHub):
        async def search_issues(self, query):
            raise UpstreamError(429, "GitHub rate limit reached", 9)
    monkeypatch.setattr(discovery, "github_discovery", Limited())
    with TestClient(app) as browser:
        response = browser.get("/api/discovery/issues")
        assert response.status_code == 429 and response.headers["retry-after"] == "9"
