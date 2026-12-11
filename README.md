# OpenSource Compass

Discover smarter. Contribute confidently.

Phase 00 is a minimal FastAPI and React foundation. The backend serves the built frontend and two JSON endpoints from one origin on port 8765. No account, database, or paid service is needed.

## Setup

Requires Python 3.14+, Node.js 24+, and npm 11+ (the versions verified in this Codespace). From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.lock
cd frontend && npm ci && cd ..
./scripts/dev-server.sh start
```

Open the private forwarded port 8765. Commands: `./scripts/dev-server.sh status`, `logs`, and `stop`. Vite remains available with `cd frontend && npm run dev` for frontend editing on port 8765 when the FastAPI server is stopped. Browser verification uses the built app served by FastAPI.

## Checks

```bash
cd backend && ../.venv/bin/python -m pytest
cd frontend && npm run lint && npm run build
git diff --check
```

See [architecture](docs/architecture.md) and [roadmap](docs/roadmap.md).
