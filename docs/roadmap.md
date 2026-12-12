# Roadmap

1. **Phase 00 — foundation (complete):** health and information API, landing page, single origin server, repeatable checks. The owner verified the actual forwarded website on port 8765 in a browser: it rendered the OpenSource Compass heading, tagline, and green Backend connected status with version 0.1.0.
2. **Phase 01A — database foundation (complete).** SQLite is the local default. SQLAlchemy defines the user identity model, Alembic manages its migration, and the landing page checks database connectivity through the readiness endpoint. The owner opened the forwarded Codespaces application on port 8765 in a browser and confirmed that both **Backend connected** and **Database connected** were green. Headless Chromium in the Codespace also rendered the heading, tagline, and both indicators without JavaScript page errors.
3. **Phase 01B — GitHub authentication (verified).** OAuth state and PKCE, SQLite sessions, centralized CSRF protection, and landing-page controls are implemented. Codespace headless Chromium 160.0.8195.19 rendered the live anonymous UI and verified loading, denial, synthetic sign-in, username, avatar and logout through an isolated local HTTPS-to-HTTP fixture. Logout returned 204 and identity then returned 401. The owner reported successful real sign-in and sign-out in the private forwarded browser after the CSRF correction; the local database then showed zero active sessions. The subsequent authenticated-write milestone must verify create, update and delete before workspace features.
4. **Contribution discovery:** integrate public project data and build browsing and filtering.
5. **Personal workspace:** bookmarks and preferences, using the verified authenticated mutation path.
6. **Recommendations and ranking:** add explainable signals after discovery data and user workflows are verified.

Each milestone should be small enough to test independently in the browser and through automated checks. No paid services are planned.
