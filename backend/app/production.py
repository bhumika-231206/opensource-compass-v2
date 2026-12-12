"""Fail fast on missing production configuration without printing secrets."""

import os

from .auth import public_origin


def validate_production():
    if os.getenv("COMPASS_ENV") != "production":
        return
    url = os.getenv("DATABASE_URL", "")
    if not url.startswith("postgresql+psycopg://") or not public_origin() or not all(
        os.getenv(key) for key in ("COMPASS_GITHUB_CLIENT_ID", "COMPASS_GITHUB_CLIENT_SECRET")
    ):
        raise RuntimeError("Production requires a PostgreSQL URL, HTTPS APP_ORIGIN and GitHub OAuth credentials")


if __name__ == "__main__":
    validate_production()
