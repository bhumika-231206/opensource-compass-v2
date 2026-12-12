# OpenSource Compass

Discover smarter. Contribute confidently.

OpenSource Compass provides public GitHub issue and repository discovery, explainable opportunity scores, optional GitHub sign-in, and a private personal workspace. FastAPI serves the React frontend and JSON API from one origin. Local development uses SQLite on port 8765; production requires PostgreSQL. Discovery needs no sign-in or paid service.

Screenshots: [desktop light](docs/screenshots/phase05/desktop-light.png), [desktop dark](docs/screenshots/phase05/desktop-dark.png), and [mobile dark](docs/screenshots/phase05/mobile-dark.png). These are development captures; replace them with public release captures after the production hostname and OAuth flow are verified.

The interface supports light and dark themes with a saved browser preference. Discover is available to everyone; Dashboard, Bookmarks, Contributions, My Notes and Profile appear after GitHub sign-in. Search filters and results remain in place while moving between workspace views.

## Personal workspace

Sign in with GitHub to save an issue from a discovery card or start tracking it. Bookmarks have search, sorting, tracked-state filtering and optional personal notes. Contributions have seven manually recorded statuses, notes, an optional GitHub pull request URL, timestamps and a history of changes that remains after a tracking record is deleted. The dashboard calculates counts and recent activity from your own saved records; it never creates sample statistics. A status of **Completed** records what you entered and does not assert that GitHub merged or accepted anything.

Profile stores preferred languages, skills, experience level, contribution types, beginner-friendly preference and unassigned-issue preference. You can edit or reset them. These preferences power the For You discovery tab; universal discovery keeps its own filters and ranking. See the [private workspace API](docs/workspace-api.md).

## Personalized intelligence

The **For You** tab ranks public issues using 50% opportunity, 35% compatibility and 15% beginner suitability. Match explanations include evidence coverage and explicitly unknown signals. Edit preferences directly from the tab, then save or track recommended issues using the existing workspace actions.

Expand **Contribution assistant** on an issue card and choose **Analyze issue** for structured guidance and a local checklist. This deterministic mode works without an AI key and cites the retrieved public issue and repository. No external AI provider is enabled or installed, and no external repository actions are performed. See [intelligence API, scoring rules and limitations](docs/intelligence-api.md).

The assistant applies fixed rules to public GitHub data. It does not generate new prose with a language model, inspect repository files, verify that an issue is suitable, or submit a contribution. Read the issue and confirm scope with maintainers before acting.

## Setup

Requires Python 3.12+ and Node.js 22+ (the container uses Python 3.12 and Node 22; the Codespace used Python 3.14 and Node 24). From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.lock
cd frontend && npm ci && cd ..
./scripts/dev-server.sh start
```

Open the private forwarded port 8765. Commands: `./scripts/dev-server.sh status`, `logs`, and `stop`. Vite remains available with `cd frontend && npm run dev` for frontend editing on port 8765 when the FastAPI server is stopped. Browser verification uses the built app served by FastAPI.

The startup script loads the ignored local `.env`, creates the ignored `data/` directory with restricted permissions, applies Alembic migrations, and checks both `/api/health` and `/api/ready`. It stops startup if migration or readiness fails. By default, the database is `data/compass.db`. To use another database, set `DATABASE_URL` in `.env`. See `.env.example` for a SQLite URL example. External database infrastructure is not provisioned.

## Configure GitHub sign-in

1. Open GitHub **Settings → Developer settings → OAuth Apps → New OAuth App**. Create a separate app for this repository. Use these registration values.

   | Setting | Value |
   | --- | --- |
   | Application name | OpenSource Compass V2 Development |
   | Homepage URL | `https://literate-fortnight-x9v555w957g2664-8765.app.github.dev` |
   | Authorization callback URL | `https://literate-fortnight-x9v555w957g2664-8765.app.github.dev/api/auth/github/callback` |
   | Description | Optional |
   | Enable Device Flow | Unchecked |

2. Put the registered app's client ID and public origin in the local `.env`. Paste the client secret directly into `COMPASS_GITHUB_CLIENT_SECRET=` in the VS Code editor. Keep the secret out of chat, screenshots and terminal history. The local file is ignored by Git and must have mode `600`.
3. Start the managed server from the repository root after saving `.env`.

   ```bash
   ./scripts/dev-server.sh stop
   ./scripts/dev-server.sh start
   ```

   The script loads `.env` for both migrations and the backend. The callback is `APP_ORIGIN` plus `/api/auth/github/callback`. If the forwarded hostname changes, update both registration URLs and `APP_ORIGIN` together.
4. Open the homepage URL in your browser while signed in to the private Codespace. Select **Sign in with GitHub**, authorize the new application, confirm your username and avatar, refresh, then select **Sign out** and refresh again to confirm anonymous access. The homepage and connectivity indicators work before credentials are supplied.

## Discover contributions

Open the website and search the Issues or Repositories tab. Filters cover programming language, issue type, beginner labels, assignment, age, activity, discussion size, and issue-text language. An exact `owner/repository` query opens that public repository's issue feed. Scores and their explanations are estimates from the first 100 public candidates returned by GitHub, not a full scan. Public visibility does not prove that a repository has an open-source license. See the [discovery API and ranking design](docs/discovery-api.md).

The server may use `COMPASS_GITHUB_API_TOKEN` in the ignored `.env` for a higher GitHub API allowance. Leave it unset for anonymous public API access. Keep any token server side; never add it to Vite environment variables or commit it. Search results are constrained to public repositories even when a token is configured.

## Migrations

From `backend/`, run `../.venv/bin/python -m alembic -c alembic.ini upgrade head` after setting `DATABASE_URL` if needed. Create future revisions with `../.venv/bin/python -m alembic -c alembic.ini revision -m "description"` and review the generated migration before applying it. Downgrades remove schema or data; use them only on disposable databases for testing. Do not downgrade the development database.

## Checks

```bash
(cd backend && timeout 90 ../.venv/bin/python -m pytest)
(cd frontend && timeout 60 npm run lint && timeout 60 npm run build)
git diff --check
```

See [architecture](docs/architecture.md), [roadmap](docs/roadmap.md), [discovery API](docs/discovery-api.md), and [workspace API](docs/workspace-api.md).

## Production preparation

The [deployment guide](docs/deployment.md) describes the zero-cost candidate architecture, required environment, OAuth callback, migration and rollback steps, free-tier limits and launch blockers. The multi-stage [Dockerfile](Dockerfile) builds the frontend and serves it from FastAPI on the same origin. `COMPASS_ENV=production` rejects startup without a PostgreSQL URL, HTTPS public origin and GitHub OAuth credentials. The production command applies Alembic migrations before serving; `/api/health` and `/api/ready` support health checks. [GitHub Actions CI](.github/workflows/ci.yml) runs backend tests, frontend lint and build. No infrastructure or external AI provider is enabled by this repository.

## Security, privacy and limits

GitHub sign-in uses OAuth state and PKCE. Sessions use Secure, HttpOnly, host-only cookies; writes require a session-specific CSRF token. Private notes, bookmarks, contribution records and preferences are stored in the configured database and scoped to the signed-in account. Sign-out revokes the server session. Public issue text is untrusted and the assistant treats it as data. GitHub OAuth access tokens are used for sign-in and are not stored. See [architecture](docs/architecture.md) and [deployment](docs/deployment.md) for details.

The application does not synchronize contribution status with GitHub. Discovery considers at most the first 100 public candidates and its scores are estimates. GitHub rate limits, free-host sleep, and database availability affect the service. Saved workspace data needs a tested backup process before public use. No external AI service is active.
