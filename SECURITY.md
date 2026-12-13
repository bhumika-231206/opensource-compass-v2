# Security

The application uses GitHub OAuth with PKCE, opaque expiring sessions, session-bound CSRF tokens and owner-scoped workspace queries. Public issue text is untrusted. The installed assistant uses deterministic rules. See [architecture](docs/architecture.md) for the implemented controls and [deployment](docs/deployment.md) for operational requirements.

## Reporting a vulnerability

Avoid posting credentials, session cookies, personal notes or exploit details in public issues. Use GitHub's private vulnerability reporting option if the owner has enabled it for this repository. If that option is unavailable, ask the maintainer to establish a private reporting channel before sharing sensitive details. Include affected versions, reproduction steps with synthetic data and the expected security boundary. No response-time commitment or bounty is currently offered.

Production secrets belong in hosting environment settings. Keep local `.env` files ignored and restricted. Rotate any exposed credential through its issuer and investigate its use. Removing a value from the latest commit does not remove it from Git history.
