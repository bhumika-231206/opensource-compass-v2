# Architecture

The public release runs at https://opensource-compass-v2.onrender.com. Production authentication and functionality at `2402cef` are owner verified. The phase verification notes below record historical development evidence. Current release capture provenance is documented in [the screenshot guide](screenshots/release/README.md).

The `backend` directory contains a FastAPI application with `/api/health`, `/api/info`, and database backed `/api/ready`. The `frontend` directory contains a React application styled with Tailwind CSS and built by Vite. FastAPI serves `frontend/dist` on the same origin as its API. The landing page displays backend and database connectivity independently.

Single origin verification matches the browser's deployed request pattern and avoids a separate proxy or cross origin settings masking integration problems. Port 8765 is used for the private forwarded Codespaces application. The dev server script builds before startup, refuses a port conflict, stores its PID and restricted logs under ignored `.runtime`, and starts a detached Uvicorn process.

SQLAlchemy 2 provides the typed user model, database engine, and scoped session lifecycle used by application code. Alembic manages versioned schema changes; startup applies migrations instead of creating tables from models. SQLite is the local default at ignored `data/compass.db`; `DATABASE_URL` permits another supported database URL without provisioning one. SQLite connections enable foreign keys. The user record stores GitHub's immutable numeric user ID as its unique external key because usernames can change. Display name and avatar URL are optional.

## OAuth request flow

The backend derives one callback from a configured canonical HTTPS origin and the literal path `/api/auth/github/callback`. Redirect destinations are fixed. Login requests a public GitHub identity with an empty scope and S256 PKCE. GitHub supports S256 for OAuth Apps. [GitHub OAuth web flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps)

Login generates independent 256-bit state and verifier values. The server stores a digest of the pair with a ten-minute deadline. The browser carries the verifier in a host-only, Secure, HttpOnly cookie. SameSite=Lax allows the cookie on GitHub's top-level GET callback. A conditional database delete consumes the matching unexpired attempt before any provider request, including on denial. Starting another login replaces the verifier in that browser.

The backend exchanges the code and verifier at GitHub and calls the authenticated user endpoint once. Both calls use fixed HTTPS endpoints, five-second I/O timeouts, a combined twelve-second deadline, and a 64 KiB response cap per call. Redirects, unexpected scopes, invalid identity data and provider failures fail closed. The app discards the token after this request. A successful callback upserts the public username and GitHub-hosted avatar by numeric GitHub ID. The browser receives a fixed redirect to the landing page. Errors use a small set of fixed labels. Uvicorn access logs are disabled by the startup script to keep callback queries out of logs, SQL parameters are hidden, and auth responses specify no-store and no-referrer.

## Session and CSRF lifecycle

Login atomically updates the user, revokes the presented session and creates a fresh random 256-bit identifier. The configured database stores its SHA-256 digest, a user foreign key and a seven-day absolute expiration. The browser receives a matching Max-Age cookie with the __Host- prefix, Path=/, Secure, HttpOnly and SameSite=Lax. Every authenticated request checks expiry. Login prunes expired rows. Logout deletes the server-side session and expires the cookie. Other browsers have independent sessions.

Login also creates an independent random 256-bit CSRF token stored in its session row. Sessions created before this migration receive one when they next request `/api/auth/csrf`. The frontend asks for the token immediately before a write, keeps it only in memory, and sends it in `X-CSRF-Token`. One middleware guard checks every unsafe `/api/` request: it requires an unexpired session and compares the submitted token to that session's token in constant time. An explicit `Sec-Fetch-Site: cross-site` fails even with a valid token. Logout revokes both the session and its token; login rotation creates new values. Other sessions and accounts cannot reuse a token. Auth responses carry `Cache-Control: no-store`, the token endpoint requires authentication, and the API sends no CORS permissions, so another origin's script cannot read the token or send the custom header through preflight. The session cookie is host-only, Secure, HttpOnly and SameSite=Lax.

The earlier mandatory `Origin == APP_ORIGIN` check rejected a genuine browser write after forwarding changed the observed Origin. A valid session-bound synchronizer token is the primary CSRF proof, so Origin equality is not a mandatory second gate. The guard still rejects an explicit cross-site Fetch Metadata signal. Origin and Host are never used to grant access, and forwarded headers are not trusted. Browser same-origin policy, no CORS, the custom header and token secrecy prevent a malicious cross-origin page from making a validated write. This follows [OWASP CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html). If a future API endpoint intentionally accepts unauthenticated writes, its security policy must be reviewed before adding it because this middleware guards all unsafe API methods.

| Endpoint | Contract |
| --- | --- |
| GET /api/auth/github/login | 303 to GitHub, or to the landing page with a fixed configuration error |
| GET /api/auth/github/callback | 303 to the landing page on completion, with a fixed error label on failure |
| GET /api/auth/me | 200 with username and nullable avatar_url, or 401 |
| GET /api/auth/csrf | 200 with token, or 401 |
| POST /api/auth/logout | 204 with empty body, 401 for an absent or expired session, 403 for a rejected write |

401 and 403 responses carry a JSON detail string. Private port forwarding adds GitHub's access gate before the app. The browser uses the public HTTPS origin for secure cookies and same-origin requests while the local worker serves HTTP. Uvicorn proxy-header processing is disabled and the application enables no CORS middleware. Temporary origin diagnostics were removed after verification. Uvicorn access logs remain disabled so callback queries cannot enter runtime logs. [Codespaces port forwarding](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace)

## Forwarded browser verification

For Phase 01B, the owner reported a successful sign-in and sign-out in the actual private forwarded browser after the centralized CSRF correction. Inspection of the local database on 2026-12-12 found one user and zero active sessions, consistent with revocation. The last request log does not show a successful logout status because access logging was disabled; the browser outcome is owner reported and the empty session table is independently observed. The isolated HTTPS browser fixture and backend tests also verify logout returns 204, clears the cookie and rejects replay of the revoked session. For Phase 01C, the owner confirmed create, edit, delete, refresh persistence and logout in the actual private forwarded browser on 2026-12-12. Exclude cookies, authorization codes, tokens and complete callback URLs from traces.

The security review follows [OWASP session guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), and [OAuth guidance](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): the login attempt is one-use and browser bound, the session identifier rotates at login, logout deletes the server record, CSRF tokens belong to individual sessions, and authenticated writes require the token even when an Origin header is rewritten by forwarding. SameSite=Lax supports the OAuth top-level callback and is defense in depth; the synchronizer token and restricted CORS are the write protection.

## Phase 01C private notes

`notes.owner_user_id` is a required foreign key to `users.id` with cascading deletion. The database indexes owner and creation time together, and enforces non-null values and title/content length limits. Each note has an internal integer ID and creation/update timestamps. The API sets the owner from the authenticated session. It rejects client-supplied owner fields and scopes every note lookup and list to that user. An inaccessible ID and a missing ID both return `404` with `Note not found`.

| Endpoint | Success contract | Other outcomes |
| --- | --- | --- |
| `GET /api/notes` | `200 {"notes": [note, ...]}`; newest first | `401` without a live session |
| `POST /api/notes` | `201 {"note": note}` | `401`, `403` for failed CSRF, `422` for invalid input |
| `PATCH /api/notes/{id}` | `200 {"note": note}` | `401`, `403`, `404`, `422` |
| `DELETE /api/notes/{id}` | `204` with no body | `401`, `403`, `404` |

The note object contains `id`, `title`, `content`, `created_at`, and `updated_at`; no owner ID is returned. Create requires a nonblank title of at most 120 characters and content of at most 10,000 characters; empty content is valid. PATCH requires at least one supplied field and uses the same limits. Unknown fields and null values are rejected. Database write errors roll back and return `503` without exposing SQL details. All `/api/notes` responses carry `Cache-Control: no-store`. The existing middleware checks the session and CSRF token for every unsafe `/api/` request, including note writes. The browser gets a fresh token immediately before each mutation and renders note content as React text.

The migration was upgraded, downgraded, and upgraded again on a disposable SQLite database; the application database is migrated by the existing server startup script. To verify in the private forwarded browser: sign in, create a note, refresh and confirm it remains; edit and refresh; delete and refresh; create a second note, sign out, and confirm the notes section disappears. The isolated Chromium run used a fresh temporary SQLite database, a synthetic session, and local HTTPS on port 8766; it passed those steps with zero JavaScript page errors. The owner separately confirmed the flow in the actual private forwarded browser.

## Phase 02 public discovery

The discovery router is guest accessible and does not use browser sessions or OAuth credentials. A separate server-side GitHub REST client optionally reads `COMPASS_GITHUB_API_TOKEN` for API calls. It uses fixed GitHub HTTPS paths, bounded concurrency, response sizes and timeouts, a short bounded in-memory cache, and rate-limit cooldown. GitHub search queries force public visibility. Exact repository discovery verifies public metadata before fetching issues. The frontend sends filter parameters to the same-origin API, cancels outdated requests, and ignores stale responses.

## Phase 03 interface

The React shell owns the current workspace view, GitHub identity, connectivity indicators, and persistent theme preference. A small inline script in the document head applies `compass-theme` before CSS renders; light is the default. Semantic CSS variables in `frontend/src/style.css` define the supplied light and dark palettes. The desktop sidebar becomes a dismissible navigation drawer on narrow screens. Discovery remains mounted while switching workspace views, preserving its current search and avoiding another API request. Changing themes also leaves discovery requests untouched.

Discovery retains the Phase 02 API and query behavior. It now separates draft filters from applied filters, presents presets and active filters, and renders result count and candidate-pool pagination. Cards use validated GitHub URLs from the API and render text as React text. Details expose the existing score components. A tab or preset that changes result type clears the previous result view immediately to prevent rendering repository data as an issue. Notes continue to use the existing session-bound CSRF request path and owner-scoped endpoints. No new backend endpoints, tables, authentication paths, or third-party assets were added.

Chromium 160.0.8195.19 against the local built site on port 8765 verified light and dark rendering, persistence after refresh, desktop and 390px mobile layouts, no horizontal overflow, filters, tabs, pagination, score explanations, empty/error recovery and zero JavaScript page errors. A disposable HTTPS server on port 8766 with a synthetic authenticated session verified notes create, edit, delete, account navigation, logout and anonymous refresh; it was stopped after the check. The owner approved this UI checkpoint, which was committed and pushed as `f32e243`.

## Phase 04 personal workspace

The `04_workspace` migration adds bookmarks, contributions, contribution events and preferences. Bookmark and contribution rows have required owner foreign keys, stable GitHub issue IDs, canonical issue locations, owner/date indexes and uniqueness constraints on both owner plus issue ID and owner plus repository/number. Contribution status is constrained to the seven supported values. Each write derives the owner from the live session and uses the existing centralized CSRF middleware. Owner-scoped reads and updates prevent cross-account access; private API responses use `Cache-Control: no-store` and `Referrer-Policy: no-referrer`.

Contribution events record create, update and delete actions with the recorded status and time. Deleting a tracking row sets the event's contribution ID to null while keeping owner-scoped history. The dashboard counts bookmarks and contribution statuses from the database and combines saved bookmarks with recent contribution events. Statuses and counts describe user records only; there is no GitHub verification of pull request state or acceptance. Preferences are stored as validated arrays and fields. Phase 05 uses them for personalized recommendations; universal discovery ranking is unchanged.

The frontend requests private data only after identity is known, uses a fresh session-bound CSRF token for every mutation, and reloads the workspace after successful writes so cards, lists and dashboard agree. It hides private views and clears displayed records on logout or account change. Chromium on a disposable HTTPS server with an isolated SQLite database and two synthetic sessions verified save/edit/delete, dashboard totals, refresh persistence, preference saving, notes regressions, logout, account isolation, both themes, and 390px layouts with no page exceptions. This synthetic test is separate from owner verification on the private forwarded site. See [workspace API](workspace-api.md).

The deterministic interpreter handles an exact owner/repository name, selected issue types, beginner intent, and common `in LANGUAGE` phrases. It strips GitHub search operators from user keywords so browser text cannot broaden the required public-only search. The response normalizer validates GitHub URLs and excludes pull requests, unavailable issues and clear non-contribution listings. It produces independent opportunity and beginner scores with visible components. The candidate pool is deliberately capped at 100 and default global issue ranking spreads the first pass across repositories. The ranking cannot establish absolute difficulty, repository license status, or exhaustive coverage. See [discovery API and scoring design](discovery-api.md).

Phase 04 owner verification: on 2026-12-12 the owner confirmed bookmarks, contribution tracking, persistence, dashboard statistics and preferences passed in the private forwarded browser. Git exclusions cover environment secrets, database files, runtime artifacts, dependencies and build output.

## Phase 05 personalized intelligence

The intelligence router derives ownership from the existing authenticated session, reads current preferences, obtains bounded public candidates through the shared GitHub client, and computes an independent compatibility score before applying the 50/35/15 ranking formula. Only public upstream responses are cached; private results are recomputed and use no-store headers. Diversity caps each repository at two displayed issues. Unknown metadata cannot become an invented match. No database schema changes are needed.

The assistant retrieves public issue context on demand and passes an explicit allowlist to a lightweight provider interface. The installed deterministic provider returns validated structured guidance. It has no external AI connection or secrets and cannot execute issue content. Provider failures or invalid output fall back deterministically, while GitHub retrieval failures remain visible errors. Existing CSRF protection covers analysis POST requests. Per-account rate limits and request/response limits bound work. See [complete scoring and API contract](intelligence-api.md).

The For You component refreshes when saved preferences change and is remounted on account identity changes. Universal discovery retains its filters and mounted state. Assistant panels abort requests when unmounted, render untrusted content as plain React text, and require an explicit Analyze action. Checklists are transient panel state.

Phase 05 automated and browser verification is recorded in [phase05-verification.md](phase05-verification.md), including isolated authenticated tests, live public GitHub checks and limitations. The owner confirmed forwarded-browser verification passed on 2026-12-12.

## Phase 06 production boundaries

The production container builds React and serves its static assets and API through one FastAPI origin. It requires `COMPASS_ENV=production`, an explicit `postgresql+psycopg://` database URL, HTTPS `APP_ORIGIN`, and GitHub OAuth credentials. Startup runs Alembic migrations before Uvicorn. A real PostgreSQL service must be exercised before launch; SQLite regression and SQL dialect compilation alone do not verify database runtime compatibility. The development server continues to use isolated local SQLite by default.

The PostgreSQL engine limits each process to two pooled connections with no overflow and waits up to ten seconds for a free connection. The Render Free configuration uses one web instance and the container runs one Uvicorn worker. The database readiness endpoint performs a live `SELECT 1`. Render receives only a healthy instance after startup migrations succeed.

The OAuth implementation keeps browser-bound state, PKCE, opaque host-only Secure cookies, session rotation, and a session-bound CSRF token. The central middleware guards all unsafe API methods. Private API responses are no-store; external GitHub URLs are validated and rendered as text links. The GitHub token used to identify a user is discarded after fetching their profile. Public discovery responses alone are cached in process. The OAuth upsert now selects the active database dialect, and frontend private state keys use the stable internal user ID so renamed or reused GitHub usernames cannot alias displayed workspace data. External AI remains disabled; the deterministic assistant receives only allowlisted public metadata and discloses its uncertainty.

The public GitHub cache is limited to 32 responses with a 90-second TTL and 2 MB response cap. Search ranking evaluates at most 100 candidates. Recommendation requests can use up to three searches and twelve repository lookups; assistant analysis uses two public lookups. Free hosting and GitHub rate limits can therefore restrict availability. Scores are estimates of visible metadata, not proof of issue difficulty, maintainer willingness or licensing. See [deployment and rollback](deployment.md) and [intelligence API](intelligence-api.md).

## Persistence relationships

```mermaid
erDiagram
    users ||--o{ auth_sessions : authenticates
    users ||--o{ notes : owns
    users ||--o{ bookmarks : saves
    users ||--o{ contributions : tracks
    users ||--o{ contribution_events : records
    users ||--o| preferences : configures
    contributions o|--o{ contribution_events : preserves_history
```

`oauth_states` stores short-lived login-attempt digests separately from account-owned records. Contribution event rows retain their owner when deletion of a tracking row clears the nullable contribution reference.
