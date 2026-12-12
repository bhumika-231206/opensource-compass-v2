"""Store independent, session-bound CSRF tokens."""

import sqlalchemy as sa
from alembic import op

revision = "01c_csrf"
down_revision = "01b_auth"
branch_labels = None
depends_on = None


def upgrade():
    # Existing sessions receive a token on their next authenticated /csrf request.
    op.add_column("auth_sessions", sa.Column("csrf_token", sa.String(43), nullable=True))


def downgrade():
    op.drop_column("auth_sessions", "csrf_token")
