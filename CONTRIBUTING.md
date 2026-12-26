# Contributing to OpenSource Compass

Start with [development instructions](AGENTS.md), [architecture](docs/architecture.md), and [security policy](SECURITY.md). Propose a focused issue and include acceptance criteria. Backend changes should include pytest coverage where relevant; frontend changes should pass npm lint/build and be checked in a browser. Follow the existing [CI workflow](.github/workflows/ci.yml) and use test fixtures without real user credentials.

Do not weaken OAuth, CSRF protections or private workspace isolation. Never commit tokens, private user data, database files or screenshots exposing personal data. Preserve deterministic ranking and explain unknown signals.

Dependency proposals are monthly and review-only; they are not automatically merged. Backend locked dependencies should be updated through the project's documented process.
