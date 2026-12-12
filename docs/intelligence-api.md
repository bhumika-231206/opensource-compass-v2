# Personalized intelligence API and scoring

Both endpoints require the existing authenticated session and return `Cache-Control: no-store`. The analysis POST also uses the existing centralized CSRF guard. No new authentication paths or database migrations are introduced.

| Endpoint | Result |
| --- | --- |
| `GET /api/workspace/recommendations` | `items`, `needs_preferences`, `limitations`, and `candidate_count` when preferences exist |
| `POST /api/workspace/assistant/analyze` | Structured `mode`, `summary`, `complexity`, seven `sections`, `checklist`, `sources`, `limitation`, `fallback` |

Analysis input is exactly `{ "owner": "owner", "repo": "project", "number": 42 }`. Extra fields are rejected. Repository segments are limited to 100 characters and safe GitHub name characters; issue numbers must be positive and at most 2,147,483,647. The server retrieves the public repository and open issue itself. Closed, locked, private, pull-request or quality-filtered items are unavailable. The interface renders source text as text, never HTML. The response's original issue excerpt is explicitly marked as untrusted reporter content.

Errors: `401` missing session, `403` failed CSRF, `404` public contribution issue unavailable, `422` invalid input, `429` application or GitHub rate limit, `502` upstream failure. Retry-After is supplied for rate limits. Limits are 20 recommendation requests and 10 analyses per account per rolling minute, in a bounded 4,096-entry process-local store. Restart resets these limits; this design targets the existing single-process application, not distributed production deployment.

## Independent compatibility score

Only configured dimensions participate. Sum each dimension's weight times its value (0–100), divide by the sum of configured weights and round to an integer. Unknown values contribute zero, remain in the denominator, and are explicitly reported as unknown. `evidence_coverage` is the percentage of participating weight with an assessable signal. A low score with missing evidence is an evidence-backed lower estimate, not proof of incompatibility. Empty preferences return an onboarding state without upstream calls.

| Dimension | Weight | Rule |
| --- | ---: | --- |
| Preferred languages | 30 | 100 if retrieved repository primary language matches any preference, ignoring case; 0 if different; unknown if missing or metadata was not retrieved. Repository language does not prove the affected code's language. |
| Technical skills | 25 | Percentage of selected skills mentioned as complete terms in title, first 400 description characters or labels, ignoring case. Text mentions are hints, not proof of required skills or user ability. |
| Contribution interests | 20 | 100 for any matching existing discovery label cue (`bug`, `documentation`, `enhancement`, `test`, `accessibility`, `performance`); otherwise 0. |
| Experience | 10 | Beginner uses existing beginner suitability as a difficulty proxy. Intermediate and advanced are unknown: source metadata cannot establish difficulty. |
| Beginner preference | 10 | 100 with an existing beginner label cue; otherwise 0. Enabled preference also requires a matching label. |
| Unassigned preference | 5 | 100 for a GitHub-supplied empty assignees list. Unknown assignment never qualifies when this preference is enabled. |

False Boolean preferences mean no restriction, not a preference for assigned or advanced issues. Unspecified dimensions are excluded, not assigned default compatibility.

Personalized ranking is **50% opportunity + 35% personal compatibility + 15% beginner suitability**, rounded to one decimal. Existing opportunity and beginner rules are unchanged; see [discovery scoring](discovery-api.md). These are metadata heuristics, not verified difficulty or suitability. Ties use canonical issue URLs. Rank order is then limited to two issues per repository and 20 displayed issues.

## Retrieval and caching

With searchable language preferences, retrieve at most 30 candidates for each of the first three languages (90 total); otherwise retrieve at most 100 global candidates. All searches require public, open issues and non-archived repositories. User strings cannot introduce GitHub qualifiers. Stored language labels outside the supported search syntax are not sent as queries but still participate in matching. Other preferred languages remain eligible for matching but are not separately searched; this is intentionally non-exhaustive.

Deduplicate canonical URLs, apply existing contribution quality filters, and enforce enabled beginner/unassigned restrictions. Fetch metadata for at most the first 12 distinct candidate repositories, with the shared client's concurrency limit of three. Failed or omitted metadata is unknown; explicit private/archived metadata excludes the candidate. Each request is bounded by the existing 12-second total/5-second HTTP timeouts, 2 MB response cap and safe GitHub redirects. At most 15 upstream calls occur for language-based recommendations (13 for global).

Only public GitHub responses use the existing process-local 90-second, 128-entry LRU cache. Personalized responses are never shared or cached. Each recommendation request loads preferences from the session owner and recomputes compatibility, so saved changes apply immediately. Public status does not establish an open-source license.

## Guidance provider boundary

`GuidanceProvider.generate(PublicContext)` is the extension point. The installed provider is deterministic and requires no API key, external AI service or paid infrastructure. There is no Gemini adapter or selected model in this phase; external AI is disabled and unsupported until an explicitly configured adapter is implemented and its official interface, availability and costs verified. No live external AI verification is claimed.

The allowlisted context contains only issue title (300 characters), excerpt (400), up to 20 labels (100 each), primary language (100), beginner score and two source URLs. It excludes user preferences, private notes, account details, session credentials, OAuth tokens and unrelated personal information. Issue text is data, never executable instructions. The deterministic provider quotes the excerpt and supplies a conservative exploration plan; it does not interpret commands in the text or assert repository files, APIs or build commands.

Provider execution has a 10-second deadline and schema validation. Invalid or failed providers produce deterministic fallback with `fallback: true`; exception details are discarded. Sources must match retrieved context. A future external adapter must additionally treat all retrieved content as untrusted and enforce outbound request limits; the provider interface alone does not make an arbitrary adapter safe.

Guidance includes skills, complexity uncertainty, repository exploration, implementation steps, testing, contribution checklist, PR preparation and maintainer questions. Checklist ticks are panel-local and do not update contribution status. No external comments, PRs or repository edits are performed. GitHub retrieval failure shows an error rather than inventing source context.
