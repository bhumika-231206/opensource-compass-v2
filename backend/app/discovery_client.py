"""Bounded, public-only GitHub REST client for discovery."""

import asyncio
import json
import os
import time
from collections import OrderedDict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import httpx

API = "https://api.github.com"
MAX_BODY = 2_000_000


class UpstreamError(Exception):
    def __init__(self, status=502, detail="GitHub is temporarily unavailable", retry_after=None):
        self.status = status
        self.detail = detail
        self.retry_after = retry_after


class GitHubDiscoveryClient:
    def __init__(self, transport=None, token=None, ttl=90):
        self.transport = transport
        self.token = token if token is not None else os.getenv("COMPASS_GITHUB_API_TOKEN", "")
        self.ttl = ttl
        self.cache = OrderedDict()
        self.sem = asyncio.Semaphore(3)
        self.blocked_until = 0.0

    async def get(self, path, params=None):
        if not path.startswith(("/search/issues", "/search/repositories", "/repos/")) or "//" in path or ".." in path:
            raise ValueError("Unsupported GitHub path")
        params = params or {}
        key = (path, tuple(sorted(params.items())))
        now = time.monotonic()
        cached = self.cache.get(key)
        if cached and cached[0] > now:
            self.cache.move_to_end(key)
            return cached[1]
        if now < self.blocked_until:
            raise UpstreamError(429, "GitHub rate limit reached", max(1, int(self.blocked_until - now)))
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                   "User-Agent": "OpenSource-Compass", "Accept-Encoding": "identity"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            async with self.sem, asyncio.timeout(12):
                async with httpx.AsyncClient(timeout=httpx.Timeout(5), follow_redirects=False,
                                             trust_env=False, transport=self.transport, headers=headers) as client:
                    url = API + path
                    for _ in range(3):
                        async with client.stream("GET", url, params=params) as response:
                            if response.status_code in (301, 302, 307, 308):
                                location = response.headers.get("location", "")
                                parsed = urlsplit(location)
                                if parsed.scheme != "https" or parsed.netloc != "api.github.com" or not parsed.path.startswith("/repos/"):
                                    raise UpstreamError()
                                url, params = location, None
                                continue
                            if response.status_code in (403, 429):
                                delay = self._retry_seconds(response.headers)
                                self.blocked_until = time.monotonic() + delay
                                raise UpstreamError(429, "GitHub rate limit reached", delay)
                            if response.status_code == 404:
                                raise UpstreamError(404, "Public repository not found")
                            if response.status_code != 200:
                                raise UpstreamError()
                            body = bytearray()
                            async for chunk in response.aiter_bytes():
                                if len(body) + len(chunk) > MAX_BODY:
                                    raise UpstreamError()
                                body.extend(chunk)
                            result = json.loads(body)
                            if not isinstance(result, (dict, list)):
                                raise UpstreamError()
                            self.cache[key] = (time.monotonic() + self.ttl, result)
                            self.cache.move_to_end(key)
                            while len(self.cache) > 128:
                                self.cache.popitem(last=False)
                            return result
                    raise UpstreamError()
        except (httpx.HTTPError, TimeoutError, ValueError, json.JSONDecodeError):
            raise UpstreamError() from None

    @staticmethod
    def _retry_seconds(headers):
        try:
            retry = int(float(headers.get("retry-after", "0")))
            if retry > 0:
                return min(retry, 3600)
        except ValueError:
            try:
                when = parsedate_to_datetime(headers["retry-after"])
                return min(3600, max(1, int((when - datetime.now(timezone.utc)).total_seconds())))
            except (ValueError, KeyError, TypeError):
                pass
        try:
            return min(3600, max(1, int(headers.get("x-ratelimit-reset", "0")) - int(time.time())))
        except ValueError:
            return 60

    async def search_issues(self, query):
        return await self.get("/search/issues", {"q": query, "per_page": 100, "page": 1})

    async def search_repositories(self, query):
        return await self.get("/search/repositories", {"q": query, "per_page": 100, "page": 1})

    async def repository(self, owner, repo):
        return await self.get(f"/repos/{owner}/{repo}")

    async def repository_issues(self, owner, repo):
        return await self.get(f"/repos/{owner}/{repo}/issues", {"state": "open", "per_page": 100, "page": 1})


github_discovery = GitHubDiscoveryClient()
