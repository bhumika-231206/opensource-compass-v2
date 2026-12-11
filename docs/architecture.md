# Architecture

The `backend` directory contains a FastAPI application with `/api/health`, `/api/info`, and database backed `/api/ready`. The `frontend` directory contains a React application styled with Tailwind CSS and built by Vite. FastAPI serves `frontend/dist` on the same origin as its API. The landing page displays backend and database connectivity independently.

Single origin verification matches the browser's deployed request pattern and avoids a separate proxy or cross origin settings masking integration problems. Port 8765 is used for the private forwarded Codespaces application. The dev server script builds before startup, refuses a port conflict, stores its PID and restricted logs under ignored `.runtime`, and starts a detached Uvicorn process.

SQLAlchemy 2 provides the typed user model, database engine, and scoped session lifecycle used by application code. Alembic manages versioned schema changes; startup applies migrations instead of creating tables from models. SQLite is the local default at ignored `data/compass.db`; `DATABASE_URL` permits another supported database URL without provisioning one. SQLite connections enable foreign keys. The only user record stores GitHub's immutable numeric user ID as its unique external key because usernames can change. Display name and avatar URL are optional. No OAuth, session, token, or personal workspace behavior is present.

Small milestones give each layer a clear verification point. Authentication and its mutations must be verified before features that depend on user identity.
