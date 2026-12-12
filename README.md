# OpenSource Compass

Discover smarter. Contribute confidently.

OpenSource Compass provides public GitHub issue and repository discovery, explainable opportunity scores, optional GitHub sign-in, and a private personal workspace. The SQLite-backed FastAPI server serves the React frontend and JSON API from one origin on port 8765. Discovery needs no sign-in or paid service.

The interface supports light and dark themes with a saved browser preference. Discover is available to everyone; Dashboard, Bookmarks, Contributions, My Notes and Profile appear after GitHub sign-in. Search filters and results remain in place while moving between workspace views.

## Personal workspace

Sign in with GitHub to save an issue from a discovery card or start tracking it. Bookmarks have search, sorting, tracked-state filtering and optional personal notes. Contributions have seven manually recorded statuses, notes, an optional GitHub pull request URL, timestamps and a history of changes that remains after a tracking record is deleted. The dashboard calculates counts and recent activity from your own saved records; it never creates sample statistics. A status of **Completed** records what you entered and does not assert that GitHub merged or accepted anything.

Profile stores preferred languages, skills, experience level, contribution types, beginner-friendly preference and unassigned-issue preference. You can edit or reset them. These preferences power the For You discovery tab; universal discovery keeps its own filters and ranking. See the [private workspace API](docs/workspace-api.md).

## Personalized intelligence

The **For You** tab ranks public issues using 50% opportunity, 35% compatibility and 15% beginner suitability. Match explanations include evidence coverage and explicitly unknown signals. Edit preferences directly from the tab, then save or track recommended issues using the existing workspace actions.

Expand **Contribution assistant** on an issue card and choose **Analyze issue** for structured guidance and a local checklist. This deterministic mode works without an AI key and cites the retrieved public issue and repository. No external AI provider is enabled or installed, and no external repository actions are performed. See [intelligence API, scoring rules and limitations](docs/intelligence-api.md).

## Setup

Requires Python 3.14+, Node.js 24+, and npm 11+ (the versions verified in this Codespace). From the repository root:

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
