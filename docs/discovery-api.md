# Public discovery API

Discovery is available without sign-in. The backend calls GitHub REST from fixed `https://api.github.com` paths. `COMPASS_GITHUB_API_TOKEN` is optional and server only. Its value never appears in API responses or frontend assets. Queries force GitHub's documented `is:public` qualifier; exact repository lookups verify `private: false` before listing issues. Do not use a token with private-repository access unless the server's public-only boundary is preserved.

## Endpoints

| Endpoint | Parameters | Result |
| --- | --- | --- |
| `GET /api/discovery/issues` | `q`, `language`, `contribution_type`, `beginner`, `unassigned`, `max_age_days`, `active_within_days`, `max_comments`, `text_language`, `sort`, `page`, `per_page` | Open public issues and separate scores |
| `GET /api/discovery/repositories` | `q`, `language`, `sort`, `page`, `per_page` | Public repositories with license metadata when GitHub provides it |
| `GET /api/repos/{owner}/{repo}/issues` | Issue filters and pagination above except `q` | Open public issues in one exact repository |

`q` may be plain words or an exact `owner/repository`. The deterministic interpreter recognizes beginner, bug, docs, feature, test, accessibility, and performance intent, plus a phrase such as `in Python`. Explicit filters take precedence. Programming language means the repository's primary language in GitHub search. `text_language=english` is a conservative script heuristic applied to issue text; `all` disables it. It is not a language classifier.

Allowed contribution types: `any`, `bugs`, `documentation`, `features`, `testing`, `accessibility`, `performance`. Issue sorts: `opportunity`, `beginner`, `newest`, `recently_updated`, `least_discussion`. Repository sorts: `best_match`, `stars`, `recently_updated`. Page is 1–5; page size is 1–20. Search text is at most 120 characters, programming language at most 40 characters, and numeric filters are bounded. Invalid values return `422`.

Each successful response has `items`, `pagination`, `limitations`, and `upstream`. `pagination.candidate_count` counts the locally accepted candidates in the first GitHub page, not every GitHub result. `upstream.total_count` is GitHub's estimate and `upstream.incomplete_results` reflects its search warning. `pagination.exhaustive` is always false. An issue item has title, text excerpt, original URL, repository name, labels, `assignment_known`, assignment count, comment count, timestamps, and two scores with breakdowns and explanations. A repository item has public metadata and a nullable SPDX license ID. GitHub's `NOASSERTION` marker is shown as unknown. `public: true` means visibility, not verified open-source licensing.

Upstream failure returns a fixed `502` detail. A missing or non-public exact repository returns `404`. GitHub rate limiting returns `429`, fixed detail, and a bounded `Retry-After` header. No upstream response body or credential is copied into errors.

## Ranking

Both scores range from 0 to 100 and use only visible metadata. Opportunity weights: availability 25, freshness 20, description 20, discussion 15, activity 20. Beginner weights: beginner labels 35, assignment 20, clarity 25, discussion 15, scope proxy 5. Unknown assignment receives the lower available points and is labeled unknown, never "Unassigned." Freshness and activity use issue timestamps; clarity uses description length and actionable words. For example, a recent unassigned issue with steps and two comments scores higher than an old assigned issue with no description. A `good first issue` label substantially raises beginner suitability, while a long discussion lowers it. Scores are estimates, not guarantees of difficulty or maintainer response.

Ranking only processes the first 100 GitHub candidates for a query. Default global issue ranking places at most two issues per repository in its first pass, then includes remaining candidates. Other sorts can still cluster repositories. Local filtering can leave pages partly filled, and an empty page does not prove GitHub has no matching issues. Search indexes and GitHub's own 1,000-result search ceiling further limit coverage. The UI states these limits.

Quality filtering excludes pull requests, closed or locked issues, duplicate URLs, short placeholders, and clear recruiting or promotional phrases. It retains software issues that merely mention a job, career, or internship. This is intentionally conservative: some spam may pass, and some legitimate posts may be excluded. Public repositories without license metadata remain discoverable with an unverified license label.

## Upstream limits and safety

Requests use a 12-second total deadline, five-second I/O timeout, at most three concurrent requests, a 2 MB response cap, and a 32-entry 90-second cache. Rate-limit responses block later calls until a bounded Retry-After or reset time. Redirects are capped and accepted only on `api.github.com` repository paths. The client never accepts an arbitrary URL from a browser request. The REST API search and repository-issue endpoints can paginate, but this milestone deliberately fetches only their first 100 entries to bound work.

GitHub references: [issue search qualifiers](https://docs.github.com/en/search-github/searching-on-github/searching-issues-and-pull-requests), [repository search qualifiers](https://docs.github.com/en/search-github/searching-on-github/searching-for-repositories), [search API](https://docs.github.com/en/rest/search/search), [issue API](https://docs.github.com/en/rest/issues/issues), [rate limits](https://docs.github.com/en/rest/rate-limit/rate-limit), [pagination](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api).
