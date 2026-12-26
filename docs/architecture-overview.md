# System at a glance

This diagram summarizes the documented single-origin release; it does not claim new runtime verification.

```mermaid
flowchart LR
    Browser[React / Tailwind browser] -->|same origin| API[FastAPI]
    API --> Discovery[Public issue discovery and ranking]
    Discovery --> GH[GitHub public metadata API]
    API --> Auth[OAuth state and PKCE]
    Auth --> GH
    API --> Workspace[Private workspace services]
    Workspace --> DB[(SQLAlchemy database)]
    Auth --> DB
    Migrations[Alembic migrations] --> DB
```

See [detailed architecture](architecture.md), [discovery design](discovery-api.md), [workspace API](workspace-api.md) and [security policy](../SECURITY.md). Ranking uses deterministic metadata, not a trained ML model.
