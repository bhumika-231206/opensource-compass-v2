# OpenSource Compass agent instructions

- Handle routine implementation, dependency installation, testing, diagnostics, and server management autonomously.
- Request owner interaction only for unavoidable permissions, authentication, or important product decisions.
- Keep tasks small, focused, and independently verifiable.
- Investigate the underlying problem before making a fix; never introduce speculative fixes.
- Never weaken authentication or security to bypass development environment problems.
- Automated tests alone do not establish that browser dependent functionality works. Verify it in a browser.
- For every frontend milestone, verify the actual rendered page and its expected behavior in a browser before marking the milestone complete. Record the browser result and environment.
- Use bounded commands and do not repeatedly run stalled tests.
- Preserve existing verified functionality.
- Use Git checkpoints after owner approved milestones. Never commit, push, or deploy without explicit approval.
- Never commit secrets or expose credentials. Never enable paid services or additional billing.
- Explain important architectural decisions in understandable language.
- Distinguish verified results from assumptions and unresolved blockers.
