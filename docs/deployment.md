# Deployment and operations

The application is deployed at https://opensource-compass-v2.onrender.com. The owner reports successful production authentication and application verification at commit `2402cef`. The instructions below cover configuration and recovery for future owner-approved operations. This documentation review accessed no production credentials or database.

## Hosting considerations

The documented deployment layout uses one Render Free Docker web service for the single-origin app and one Neon Free PostgreSQL project for persistence. The owner must evaluate availability and data durability before a public launch. Render's Free web service sleeps after 15 idle minutes, needs roughly a minute to wake, has an ephemeral filesystem and shares 750 free instance hours per workspace each month. Its included bandwidth and build minutes have limits; without a payment method excess use can suspend service/builds, while an account with billing can incur charges. Render Free Postgres expires after 30 days, so it is unsuitable for persistent accounts. See [Render Free limits](https://render.com/docs/free) and [Docker deployment](https://render.com/docs/docker).

The earlier deployment plan recorded that Neon Free advertises 100 compute unit hours per project each month and 1 GB storage per project, with compute that suspends after 5 idle minutes. Check the current plan and connection limits before creating a project; a higher plan is billable. An alternative is Supabase Free: 500 MB database quota, shared CPU and 500 MB RAM, up to two active projects, and a pause after roughly one week of low activity. Its Free plan does not provide downloadable database backups. See [Neon Free plan](https://neon.com/blog/how-to-make-the-most-of-neons-free-plan), [Neon idle behavior](https://neon.com/faqs), [Supabase pricing](https://supabase.com/pricing), and [Supabase production checklist](https://supabase.com/docs/guides/deployment/going-into-prod). All free plans can change and do not promise production availability.

Plan quotas below are historical planning references and must be checked against provider documentation before operational decisions. The current database provider and billing configuration were not inspected in this review.

## Required configuration

The checked-in [Render Blueprint](../render.yaml) specifies one Free Docker web service, `main`, `/api/ready`, and automatic deploys off. It does not create a database or deploy anything until the owner explicitly imports it and approves the initial deployment. Render supplies HTTPS for its `onrender.com` hostname. Leave the Docker command override empty so the image runs `/srv/scripts/start-production.sh`. Render supplies `PORT` (normally `10000`); the script binds `0.0.0.0:${PORT:-8000}`. Do not configure a separate static site, persistent disk, paid pre-deploy command or external AI service. The application uses a PostgreSQL pool of two connections, no overflow, and a ten-second wait per process.

| Variable | Required value |
| --- | --- |
| `COMPASS_ENV` | Literal `production` (set by Blueprint and Dockerfile) |
| `APP_ORIGIN` | Exact Render public origin, `https://YOUR-SERVICE.onrender.com`, no path or trailing slash |
| `DATABASE_URL` | Neon **direct** PostgreSQL URL with SQLAlchemy driver: `postgresql+psycopg://USER:PASSWORD@HOST/DB?sslmode=require`; preserve any Neon-required `channel_binding` parameter and URL-encode reserved password characters |
| `COMPASS_GITHUB_CLIENT_ID` | Client ID of a **new production** GitHub OAuth app |
| `COMPASS_GITHUB_CLIENT_SECRET` | Client secret of that production app; enter only in Render's secret field |
| `COMPASS_GITHUB_API_TOKEN` | Optional server-side GitHub token for public discovery; leave unset initially |
| `PORT` | Render-provided decimal port; no manual override needed |

There is no external AI environment variable or provider integration to activate. Do not add an AI key. Enter all secret values in Render's environment settings, never in Git, build arguments, screenshots or logs. `APP_ORIGIN` must match the browser URL exactly because the callback URL and Secure cookie behavior depend on it. The `.env` file and port 8765 are local development only.

After Render assigns the final hostname, create a separate GitHub OAuth app in **GitHub Settings → Developer settings → OAuth Apps → New OAuth App**. Set **Application name** to `OpenSource Compass V2 Production`, **Homepage URL** to the exact `APP_ORIGIN`, **Authorization callback URL** to `APP_ORIGIN` followed by `/api/auth/github/callback`, and **Enable Device Flow** to unchecked. Generate a new client secret. Enter the new client ID and secret in Render. Keep the existing development OAuth app and its callback unchanged. Do not reuse development credentials.

1. Review CI and run local regression checks. Keep the repository private unless the owner separately authorizes a visibility change.
2. Create a new Neon Free PostgreSQL project and the Render Free web service only after owner approval. In Neon's Connect dialog turn **Connection pooling** off for the direct connection, then change the URL prefix from `postgresql://` to `postgresql+psycopg://` for SQLAlchemy. Keep `sslmode=require` and any other Neon-required query parameters. Set it as secret `DATABASE_URL`, never in Git or build arguments.
3. Register a dedicated GitHub OAuth app for the exact HTTPS public origin. Set its callback to `APP_ORIGIN` + `/api/auth/github/callback`; disable wildcard callback matching. Set `COMPASS_GITHUB_CLIENT_ID` and `COMPASS_GITHUB_CLIENT_SECRET` as server-side secrets. Keep `COMPASS_GITHUB_API_TOKEN` unset unless a separate server-side public discovery token is approved. No browser token or AI key is required. See [GitHub OAuth setup](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/creating-an-oauth-app) and [callback guidance](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps).
4. Set `COMPASS_ENV=production` and `APP_ORIGIN` to the exact public HTTPS origin without a trailing slash. Select Docker runtime and configure `/api/ready` as health check. Keep automatic deploys **Off** and deploy manually only after approval. The image's startup command applies `alembic upgrade head`, then starts Uvicorn with access logs and proxy-header trust disabled. HTTP request paths and query strings therefore do not enter access logs. The app derives its callback from the explicit origin.
5. Verify `/api/health`, `/api/ready`, the rendered homepage, public discovery, OAuth login/logout, private CRUD, and cross-account isolation on a disposable production-like database before opening to users. Review the database's backup and restore capability. A free plan without reliable backups is a launch risk for private notes and tracking data.

## Migration and rollback

Before a release, take a restorable database backup where the provider supports one and record the current image/commit. Inspect Alembic revisions and apply `python -m alembic -c backend/alembic.ini upgrade head` with the intended `DATABASE_URL` in the environment; the container startup does this automatically on a single instance. Test migration on a disposable PostgreSQL database first. If startup or readiness fails, retain the previous image and investigate. Roll back application code to a previously working image/commit. Do not run an Alembic downgrade against user data without a reviewed recovery plan; restore a verified backup if a migration is incompatible. Render Free rollbacks cover only the two most recent deploys and do not roll back the database.

No external AI service is configured. The installed assistant is deterministic and cannot inspect repository files. Its public issue text is untrusted input and is never executed or sent with private notes or credentials. A future external provider requires its own security and cost review plus explicit owner approval.
