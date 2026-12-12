# Private workspace API

All `/api/workspace` endpoints require a live authenticated session. Every write also requires the existing `X-CSRF-Token` guard. Responses use `Cache-Control: no-store` and `Referrer-Policy: no-referrer`. An absent or expired session returns `401`, rejected mutation verification returns `403`, inaccessible or missing records return `404`, duplicate issues return `409`, invalid input returns `422`, and a database write failure returns `503`. Ownership is always taken from the session; client owner fields are rejected.

| Endpoint | Result |
| --- | --- |
| `GET /api/workspace/bookmarks` | `{ "bookmarks": [...] }`, newest first |
| `POST /api/workspace/bookmarks` | `201 { "bookmark": ... }` |
| `PATCH /api/workspace/bookmarks/{id}` | `200 { "bookmark": ... }` |
| `DELETE /api/workspace/bookmarks/{id}` | `204` |
| `GET /api/workspace/contributions` | `{ "contributions": [...] }`, recently updated first |
| `POST /api/workspace/contributions` | `201 { "contribution": ... }` |
| `PATCH /api/workspace/contributions/{id}` | `200 { "contribution": ... }` |
| `DELETE /api/workspace/contributions/{id}` | `204`; history remains |
| `GET /api/workspace/contributions/history` | `{ "history": [...] }`, latest 100 events |
| `GET /api/workspace/dashboard` | Real counts, status distribution, latest 10 activity items |
| `GET /api/workspace/preferences` | Saved fields or empty defaults |
| `PUT /api/workspace/preferences` | Replace all preferences |
| `DELETE /api/workspace/preferences` | Reset to defaults; `204` |

To create a bookmark or contribution, send `github_issue_id` (positive GitHub issue ID), `repository` (`owner/repository`), `issue_number` (positive), `title` (1–300 characters) and a matching canonical `https://github.com/{owner}/{repository}/issues/{number}` URL. Bookmarks may also include `notes` (at most 10,000 characters). A bookmark PATCH replaces `notes`. Contribution create may include `status` (default `interested`), `notes` and `pull_request_url`; PATCH accepts at least one of these fields. A pull request URL must match `https://github.com/{owner}/{repository}/pull/{number}`. The API validates URL shape and consistency but does not fetch GitHub to prove that a client-submitted issue ID or pull request exists. Database uniqueness prevents multiple records for the same issue ID or canonical repository/number within one account.

Statuses: `interested`, `exploring`, `in_progress`, `pull_request_submitted`, `under_review`, `completed`, `on_hold`. Each contribution response has `verification: "manual"`. Dashboard results also have `verification: "manual"`. A `completed` value is a user's own record, not evidence of a merged or accepted contribution.

Preferences contain `languages` and `skills` (up to 20 distinct labels of 1–50 characters each), `experience_level` (`unspecified`, `beginner`, `intermediate`, `advanced`), `contribution_types` (unique values from `bugs`, `documentation`, `features`, `testing`, `accessibility`, `performance`), and Boolean `beginner_friendly` and `unassigned_only`. The profile page saves these for the authenticated For You recommendation endpoint. Universal public discovery does not use them. See [intelligence API](intelligence-api.md).
