# OpenSource Compass

**Discover smarter. Contribute confidently.**

A full-stack application for discovering public GitHub opportunities, understanding ranking signals, and organizing a private contribution workspace.

[![CI](https://github.com/bhumika-231206/opensource-compass-v2/actions/workflows/ci.yml/badge.svg)](https://github.com/bhumika-231206/opensource-compass-v2/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)
![React 19](https://img.shields.io/badge/React-19-149ECA)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)

[Try the live application](https://opensource-compass-v2.onrender.com) · [Architecture](docs/architecture.md)

The owner verified production authentication and application functionality at release commit `2402cef`. Free hosting may take time to wake after inactivity. This documentation preparation used isolated local fixtures.

## At a glance

| Area | What reviewers can inspect |
| --- | --- |
| Product | [Hosted application](https://opensource-compass-v2.onrender.com/) and [demonstration screenshots](#product-gallery) |
| Ranking | [Explainable ranking design](docs/discovery-api.md) and [deterministic recommendations](docs/intelligence-api.md); not a trained ML model |
| Engineering | [Architecture and security design](docs/architecture.md), [API](docs/workspace-api.md) and [deployment](docs/deployment.md) |
| Verification | [GitHub Actions run #5](https://github.com/bhumika-231206/opensource-compass-v2/actions/runs/50326255916) passed backend tests, frontend lint/build and whitespace checks at commit `37ff21039a9d5279e590a6e82832add7171ad7e4` |

Hosted CI verifies software checks, not recommendation effectiveness or current production availability. The release gallery uses labeled synthetic fixtures.

## What you can do

- Search public issues and repositories with language, contribution type, assignment, age and activity filters.
- Inspect explainable opportunity and beginner suitability scores calculated from public metadata.
- Sign in with GitHub to save bookmarks, private notes and contribution progress across seven manual statuses.
- Set language, skill and contribution preferences for personalized recommendations with evidence coverage and unknown signals.
- Expand the contribution assistant for deterministic guidance, source links and a local checklist.
- Switch between persistent light and dark themes and use the responsive mobile layout.

Contribution statuses record what the user enters. A completed status makes no claim about GitHub merges. The assistant uses fixed rules and retrieved public context. It requires no language model or external AI service.

## Product gallery

All images below use an isolated synthetic account, synthetic workspace records and mocked GitHub responses. Each image carries a demonstration caption. Counts and issue titles illustrate interface behavior and are unrelated to actual usage or contributions.

![Light theme discovery with synthetic issues](docs/screenshots/release/discovery-light.webp)

| Dark discovery | Personal dashboard |
| --- | --- |
| ![Dark discovery](docs/screenshots/release/discovery-dark.webp) | ![Synthetic personal dashboard](docs/screenshots/release/dashboard.webp) |
| Bookmarks | Contribution tracking |
| ![Synthetic bookmarks](docs/screenshots/release/bookmarks.webp) | ![Manual contribution tracking](docs/screenshots/release/contributions.webp) |
| Personalized recommendations | Deterministic contribution assistant |
| ![Personalized recommendations](docs/screenshots/release/recommendations.webp) | ![Deterministic assistant](docs/screenshots/release/assistant.webp) |

<img src="docs/screenshots/release/mobile.webp" alt="Mobile discovery with demonstration data" width="390">

[Capture method and limitations](docs/screenshots/release/README.md)

## Technology and architecture

| Layer | Technologies |
| --- | --- |
| Interface | React 19, Vite 7, Tailwind CSS 4 |
| API | Python 3.12+, FastAPI, Uvicorn, HTTPX |
| Persistence | SQLAlchemy 2, Alembic, SQLite locally, PostgreSQL in production |
| Identity and write protection | GitHub OAuth with PKCE, opaque server sessions, session-bound CSRF tokens |
| Verification | pytest, ESLint, production Vite build, Chromium browser checks |
| Hosting | Docker application on Render |

```mermaid
flowchart LR
    Browser[React browser interface] -->|Same-origin JSON requests| API[FastAPI]
    API --> DB[(SQLAlchemy / SQLite or PostgreSQL)]
    API -->|Public discovery metadata| GitHub[GitHub REST API]
    API --> Rank[Explainable ranking and deterministic guidance]
    API -->|OAuth code exchange with PKCE| OAuth[GitHub OAuth]
    Vite[Vite production build] --> Static[Static assets served by FastAPI]
    Static --> Browser
```

Universal discovery ranks at most the first 100 public candidates. Personalized ranking combines 50% opportunity, 35% compatibility and 15% beginner suitability, with bounded retrieval and repository diversity. Scores estimate suitability from available metadata. Public repository visibility does not establish an open-source license.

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

## Optional GitHub sign-in

Create a dedicated development GitHub OAuth App for your own HTTPS forwarded origin. Set its homepage to that origin and its callback to the origin plus `/api/auth/github/callback`. Keep Device Flow unchecked. Configure `APP_ORIGIN`, `COMPASS_GITHUB_CLIENT_ID` and `COMPASS_GITHUB_CLIENT_SECRET` in the ignored local `.env` with mode `600`, then restart the managed server. Enter secrets locally and keep them out of chat, logs and commits. The hostname in `.env.example` is a historical development example and must be replaced.

Public discovery works without sign-in. Authenticated workspace features require OAuth configuration. See the [deployment guide](docs/deployment.md) for production configuration.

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

## Documentation and launch materials

- [Architecture and security design](docs/architecture.md)
- [Discovery API and scoring](docs/discovery-api.md)
- [Private workspace API](docs/workspace-api.md)
- [Recommendations and deterministic guidance API](docs/intelligence-api.md)
- [Deployment and rollback](docs/deployment.md)
- [Security reporting guidance](SECURITY.md)
- [Release verification and review checklist](docs/release-review.md)

## License

Licensed under the [MIT License](LICENSE). Copyright © 2026 Bhumika.

## Project walkthrough

![Animated walkthrough of OpenSource Compass fixture screens](docs/demo-walkthrough.gif)

A three-frame slideshow of the previously reviewed public screenshots, not a live recording. [Quality checks and measured coverage](docs/quality-checks.md).

[![CodeQL](https://github.com/bhumika-231206/opensource-compass-v2/actions/workflows/codeql.yml/badge.svg)](https://github.com/bhumika-231206/opensource-compass-v2/actions/workflows/codeql.yml) [![Documentation evidence](https://github.com/bhumika-231206/opensource-compass-v2/actions/workflows/docs-check.yml/badge.svg)](https://github.com/bhumika-231206/opensource-compass-v2/actions/workflows/docs-check.yml)
