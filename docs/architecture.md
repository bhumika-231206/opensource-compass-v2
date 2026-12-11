# Architecture

The `backend` directory contains a FastAPI application with `/api/health` and `/api/info`. The `frontend` directory contains a React application styled with Tailwind CSS and built by Vite. FastAPI serves `frontend/dist` on the same origin as its API. The landing page fetches both endpoints and displays loading, connected, or error status.

Single origin verification matches the browser's deployed request pattern and avoids a separate proxy or cross origin settings masking integration problems. Port 8765 is used for the private forwarded Codespaces application. The dev server script builds before startup, refuses a port conflict, stores its PID and restricted logs under ignored `.runtime`, and starts a detached Uvicorn process.

Small milestones give each layer a clear verification point. Authentication must be implemented and its mutations verified before adding features that depend on user identity. This foundation deliberately has no persistent storage or external service.
