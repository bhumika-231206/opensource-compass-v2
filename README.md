# OpenSource Compass

Discover smarter. Contribute confidently.

Phase 01B adds optional GitHub sign-in to the SQLite-backed FastAPI and React application. The backend serves the built frontend and JSON endpoints from one origin on port 8765. No account sign in or paid service is needed.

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

## Migrations

From `backend/`, run `../.venv/bin/python -m alembic -c alembic.ini upgrade head` after setting `DATABASE_URL` if needed. Create future revisions with `../.venv/bin/python -m alembic -c alembic.ini revision -m "description"` and review the generated migration before applying it. Downgrades remove schema or data; use them only on disposable databases for testing. Do not downgrade the development database.

## Checks

```bash
(cd backend && timeout 60 ../.venv/bin/python -m pytest)
(cd frontend && timeout 60 npm run lint && timeout 60 npm run build)
git diff --check
```

See [architecture](docs/architecture.md) and [roadmap](docs/roadmap.md).
