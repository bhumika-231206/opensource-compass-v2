# Release screenshot provenance

Captured on 2026-12-13 with Chromium 156.0.8078.79 through Playwright on Linux. Desktop viewport was 1440 × 1100 and mobile viewport was 390 × 844, with device scale factor 1, en-US locale and reduced motion. Images are full-page WebP captures at quality 88, totaling approximately 826 KB. All eight files were visually inspected together after capture.

| File | View |
| --- | --- |
| `discovery-light.webp` | Light discovery |
| `discovery-dark.webp` | Dark discovery |
| `dashboard.webp` | Personal dashboard |
| `bookmarks.webp` | Saved issues and notes |
| `contributions.webp` | Manual statuses and history |
| `recommendations.webp` | Preference compatibility and ranked results |
| `assistant.webp` | Expanded deterministic guidance |
| `mobile.webp` | Discovery at mobile width |

## Isolation and method

A disposable SQLite database in a temporary directory was migrated using the existing test fixture. The existing OAuth test provider authenticated an invented identity named `compass-demo-synthetic`. Three invented `compass-demo/sample-project` issues were supplied with HTTPX MockTransport through the client's existing transport hook. These are fictional repository references and issue records.

Bookmarks and contribution records were created through the existing API with valid session-bound CSRF tokens. Preferences were saved through that API. Dashboard counts, ranking explanations and assistant guidance were calculated by existing application code. A Playwright route forwarded local browser requests to FastAPI TestClient, serving the built interface and local APIs at the reserved test origin `https://compass.example`. The route handled the synthetic session within the isolated test client. This is a screenshot fixture and does not validate cookie delivery across a production browser OAuth flow.

The capture used existing backend test helpers and browser tooling outside the checkout. No application client, authentication implementation or production system was changed. The temporary database and browser context were disposed after capture. No production account, database or credential was accessed.

A footer was added to the capture DOM to identify synthetic records and mocked responses. The capture footer is presentation metadata. The underlying product interface is the production build. All images visibly identify demonstration data and the synthetic username.

## Network limitation

Codex Cloud requires its configured proxy for the GitHub API. The working discovery client explicitly uses `trust_env=False`, so local live discovery can return HTTP 502. These captures use mocked GitHub responses through an existing test transport. They establish local rendered behavior with controlled inputs. Production authentication and functionality are owner-reported at release commit `2402cef`.

## Reproduction outline

Install locked backend and frontend dependencies, build the frontend, and use `backend/tests/test_notes.py`'s `notes_site` fixture with a fresh temporary directory. Authenticate with `test_auth.provider` and `signed_in`, then restore HTTPX's original AsyncClient before installing a MockTransport client into discovery, intelligence and assistant modules. Create synthetic workspace records through TestClient with `token_headers`. Route Chromium's reserved test origin to that client, navigate the actual interface, wait for result cards and assistant guidance, and capture WebP images. Keep every fixture credential inside the temporary test process.
