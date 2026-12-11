# OpenSource Compass

Discover smarter. Contribute confidently.

Phase 01A adds a local SQLite database foundation to the minimal FastAPI and React application. The backend serves the built frontend and JSON endpoints from one origin on port 8765. No account sign in or paid service is needed.

## Setup

Requires Python 3.14+, Node.js 24+, and npm 11+ (the versions verified in this Codespace). From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.lock
cd frontend && npm ci && cd ..
./scripts/dev-server.sh start
```

Open the private forwarded port 8765. Commands: `./scripts/dev-server.sh status`, `logs`, and `stop`. Vite remains available with `cd frontend && npm run dev` for frontend editing on port 8765 when the FastAPI server is stopped. Browser verification uses the built app served by FastAPI.

The startup script creates the ignored `data/` directory with restricted permissions, applies Alembic migrations, and checks both `/api/health` and `/api/ready`. It stops startup if migration or readiness fails. By default, the database is `data/compass.db`. To use another database, export `DATABASE_URL` before starting the server. See `.env.example` for a SQLite URL example. External database infrastructure is not provisioned.

## Migrations

From `backend/`, run `../.venv/bin/python -m alembic -c alembic.ini upgrade head` after setting `DATABASE_URL` if needed. Create future revisions with `../.venv/bin/python -m alembic -c alembic.ini revision -m "description"` and review the generated migration before applying it. Downgrades remove schema or data; use them only on disposable databases for testing. Do not downgrade the development database.

## Checks

```bash
cd backend && ../.venv/bin/python -m pytest
cd frontend && npm run lint && npm run build
git diff --check
```

See [architecture](docs/architecture.md) and [roadmap](docs/roadmap.md).
