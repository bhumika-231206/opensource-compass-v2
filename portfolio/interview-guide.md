# Interview guide

## Architecture

Explain the request path from React through same-origin FastAPI endpoints to SQLAlchemy and GitHub. Vite produces static assets served by the API process, simplifying browser origin handling. Discuss the tradeoff between operational simplicity and independently scaling frontend and API deployments. Start with the README diagram and trace a discovery request in `backend/app/discovery.py`.

## Ranking algorithms

Opportunity weights are availability 25, freshness 20, description 20, discussion 15 and activity 20. Beginner suitability uses beginner labels 35, assignment 20, clarity 25, discussion 15 and scope 5. These metadata heuristics estimate suitability. Explain why an unknown assignment cannot be labeled unassigned.

Personalized ranking is `0.50 × opportunity + 0.35 × compatibility + 0.15 × beginner`, rounded to one decimal. Compatibility weights are language 30, skills 25, contribution type 20, experience 10, beginner preference 10 and unassigned preference 5. Only specified dimensions participate. Explain known mismatches versus missing evidence and evidence coverage. Walk through the exact rules in `docs/intelligence-api.md`.

Universal discovery takes at most 100 candidates. Personalized retrieval uses up to three language searches of 30 candidates, or 100 global candidates, and at most 12 repository metadata lookups. Results cap at 20 and two per repository. Explain how bounds, a concurrency limit of three and a short public-response cache trade completeness for predictable work. Discuss how you would evaluate ranking with labeled relevance data without claiming that evaluation already exists.

## OAuth and sessions

Trace the login redirect, S256 challenge, browser-bound verifier, one-use state, code exchange and profile request. State expires in ten minutes. Sessions rotate at login, expire after seven days and store a digest of the opaque identifier server-side. Cookies use the __Host- prefix, Secure, HttpOnly, Path=/ and SameSite=Lax. Explain why the numeric GitHub identity is stable when a username changes. Provider access tokens are discarded after profile retrieval.

## CSRF and authorization

Explain why an HttpOnly cookie alone cannot prevent CSRF. The frontend fetches a session-bound synchronizer token before writes and sends `X-CSRF-Token`. The server compares tokens in constant time and rejects explicit cross-site Fetch Metadata. No CORS permissions are granted. Origin equality is not the authorization mechanism because forwarding can rewrite it. Each owner-scoped lookup still requires authorization, even with a valid CSRF token. Logout revokes the server session.

## Database design

Draw users, auth_sessions, oauth_states, notes, bookmarks, contributions, contribution_events and preferences. Explain foreign keys, owner-based queries and composite indexes. Bookmark and contribution uniqueness is enforced per owner and issue identity/location. Contribution events survive tracking deletion through a nullable contribution foreign key. SQLite supports local development and PostgreSQL production. Discuss migration review and a restore plan before destructive changes.

## Deterministic assistant

Explain the public context allowlist, bounded excerpt, schema validation, source checking and deterministic fallback. The installed provider applies fixed rules. It does not inspect repository code or use a generative model. Checklist state stays in the panel. Treat issue text as untrusted data. Describe a future provider adapter as proposed work requiring privacy, security and cost review.

## Testing

Discuss pytest coverage for OAuth failure handling, session revocation, CSRF, cross-account isolation, migrations, ranking, upstream limits and deterministic guidance. Frontend lint and a production build catch different failure classes. Chromium confirms rendered behavior. Release screenshots use real local API handlers with mocked GitHub responses and isolated SQLite. They provide presentation evidence and do not establish live provider or production database behavior.

## Deployment

Explain the multi-stage Docker build, single API service, PostgreSQL requirement, migrations before Uvicorn startup and separate liveness/readiness endpoints. The owner verified the deployed release at `2402cef`. Explain ephemeral web filesystems, cold starts and the need for tested database backups. Application rollback and schema rollback require separate decisions. Never claim a backup restore drill or load test without evidence.

## Discussion prompts

- What happens when GitHub rate limits a request? Trace the retry delay and UI error.
- How do old sessions obtain a CSRF token after migration?
- Why can metadata scores disagree with a maintainer’s difficulty assessment?
- How would you add reliable ranking evaluation and pagination beyond bounded candidates?
- How would you test concurrent writes and PostgreSQL-specific behavior?
- Which privacy decisions would change before introducing an external guidance provider?

Use concrete code paths and acknowledge unmeasured behavior. Keep proposed improvements distinct from implemented capabilities.
