"""admins, feedback details, rate limit counters

Revision ID: cd3bd580839a
Revises: 13bcf1f824d1
Create Date: 2026-12-21 17:57:49.488196

Drafted with `alembic revision --autogenerate`, then reviewed by hand: the two check
constraints on feedback were added by hand (autogenerate doesn't detect them).
`login_failures` is replaced by the general counters; its rows are short-lived and dropped.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "cd3bd580839a"
down_revision: str | Sequence[str] | None = "13bcf1f824d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "rate_limit_counters",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("name", "key", "window_start", name=op.f("pk_rate_limit_counters")),
    )
    op.create_index("ix_rate_limit_counters_window_start", "rate_limit_counters", ["window_start"])
    op.drop_index(op.f("ix_login_failures_email_hash_created_at"), table_name="login_failures")
    op.drop_table("login_failures")

    op.add_column("feedback", sa.Column("reason", sa.Text(), nullable=True))
    op.add_column("feedback", sa.Column("impression_id", sa.BigInteger(), nullable=True))
    op.add_column("feedback", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        "uq_feedback_user_job", "feedback", ["user_id", "job_id"], unique=True,
        postgresql_where=sa.text("job_id IS NOT NULL"),
    )  # fmt: skip
    op.create_index(
        "uq_feedback_user_message", "feedback", ["user_id", "message_id"], unique=True,
        postgresql_where=sa.text("message_id IS NOT NULL"),
    )  # fmt: skip
    op.create_foreign_key(
        op.f("fk_feedback_impression_id_recommendation_impressions"),
        "feedback", "recommendation_impressions", ["impression_id"], ["id"], ondelete="SET NULL",
    )  # fmt: skip
    op.create_check_constraint(
        op.f("ck_feedback_comment_length"), "feedback", "char_length(comment) <= 500"
    )
    op.create_check_constraint(
        op.f("ck_feedback_reason_format"), "feedback", "reason ~ '^[a-z_]{1,40}$'"
    )

    op.add_column(
        "users",
        sa.Column("is_admin", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("users", "is_admin")

    op.drop_constraint(op.f("ck_feedback_reason_format"), "feedback", type_="check")
    op.drop_constraint(op.f("ck_feedback_comment_length"), "feedback", type_="check")
    op.drop_constraint(
        op.f("fk_feedback_impression_id_recommendation_impressions"), "feedback",
        type_="foreignkey",
    )  # fmt: skip
    op.drop_index("uq_feedback_user_message", table_name="feedback")
    op.drop_index("uq_feedback_user_job", table_name="feedback")
    op.drop_column("feedback", "updated_at")
    op.drop_column("feedback", "impression_id")
    op.drop_column("feedback", "reason")

    op.create_table(
        "login_failures",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("email_hash", sa.TEXT(), autoincrement=False, nullable=False),
        sa.Column(
            "created_at",
            postgresql.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            autoincrement=False,
            nullable=False,
        ),  # fmt: skip
        sa.PrimaryKeyConstraint("id", name=op.f("pk_login_failures")),
    )
    op.create_index(
        op.f("ix_login_failures_email_hash_created_at"), "login_failures",
        ["email_hash", "created_at"],
    )  # fmt: skip
    op.drop_index("ix_rate_limit_counters_window_start", table_name="rate_limit_counters")
    op.drop_table("rate_limit_counters")
