"""Add owner-scoped private notes."""

import sqlalchemy as sa
from alembic import op

revision = "01d_notes"
down_revision = "01c_csrf"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(title) BETWEEN 1 AND 120", name="ck_notes_title_length"),
        sa.CheckConstraint("length(content) <= 10000", name="ck_notes_content_length"),
    )
    op.create_index("ix_notes_owner_created", "notes", ["owner_user_id", "created_at"])


def downgrade():
    op.drop_index("ix_notes_owner_created", table_name="notes")
    op.drop_table("notes")
