"""Persistent owner-scoped personal workspace."""

import sqlalchemy as sa
from alembic import op

revision = "04_workspace"
down_revision = "01d_notes"
branch_labels = None
depends_on = None


def issue_columns():
    return [
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("github_issue_id", sa.BigInteger(), nullable=False),
        sa.Column("repository", sa.String(255), nullable=False),
        sa.Column("issue_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("url", sa.String(2048), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    ]


def upgrade():
    op.create_table("bookmarks", *issue_columns(),
                    sa.UniqueConstraint("owner_user_id", "github_issue_id", name="uq_bookmarks_owner_issue"),
                    sa.UniqueConstraint("owner_user_id", "repository", "issue_number", name="uq_bookmarks_owner_location"),
                    sa.CheckConstraint("github_issue_id > 0", name="ck_bookmarks_issue_id"))
    op.create_index("ix_bookmarks_owner_created", "bookmarks", ["owner_user_id", "created_at"])
    op.create_table("contributions", *issue_columns(),
                    sa.Column("status", sa.String(32), nullable=False),
                    sa.Column("pull_request_url", sa.String(2048)),
                    sa.UniqueConstraint("owner_user_id", "github_issue_id", name="uq_contributions_owner_issue"),
                    sa.UniqueConstraint("owner_user_id", "repository", "issue_number", name="uq_contributions_owner_location"),
                    sa.CheckConstraint("github_issue_id > 0", name="ck_contributions_issue_id"),
                    sa.CheckConstraint("status IN ('interested','exploring','in_progress','pull_request_submitted','under_review','completed','on_hold')", name="ck_contributions_status"))
    op.create_index("ix_contributions_owner_updated", "contributions", ["owner_user_id", "updated_at"])
    op.create_table("contribution_events",
                    sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
                    sa.Column("contribution_id", sa.Integer(), sa.ForeignKey("contributions.id", ondelete="SET NULL")),
                    sa.Column("github_issue_id", sa.BigInteger(), nullable=False),
                    sa.Column("title", sa.String(300), nullable=False),
                    sa.Column("action", sa.String(20), nullable=False),
                    sa.Column("status", sa.String(32), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_contribution_events_owner_created", "contribution_events", ["owner_user_id", "created_at"])
    op.create_table("preferences",
                    sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
                    sa.Column("languages", sa.JSON(), nullable=False),
                    sa.Column("skills", sa.JSON(), nullable=False),
                    sa.Column("experience_level", sa.String(20), nullable=False),
                    sa.Column("contribution_types", sa.JSON(), nullable=False),
                    sa.Column("beginner_friendly", sa.Boolean(), nullable=False),
                    sa.Column("unassigned_only", sa.Boolean(), nullable=False),
                    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))


def downgrade():
    op.drop_table("preferences")
    op.drop_index("ix_contribution_events_owner_created", table_name="contribution_events")
    op.drop_table("contribution_events")
    op.drop_index("ix_contributions_owner_updated", table_name="contributions")
    op.drop_table("contributions")
    op.drop_index("ix_bookmarks_owner_created", table_name="bookmarks")
    op.drop_table("bookmarks")
