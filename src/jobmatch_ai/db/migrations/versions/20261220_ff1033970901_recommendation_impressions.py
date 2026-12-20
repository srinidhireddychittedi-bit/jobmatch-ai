"""recommendation impressions

Revision ID: ff1033970901
Revises: 5dbd2c0c0e31
Create Date: 2026-12-20 22:35:42.162753

Drafted with `alembic revision --autogenerate`, then reviewed by hand.
"""

from collections.abc import Sequence

import pgvector.sqlalchemy  # noqa: F401  (autogenerate renders vector columns with this module)
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "ff1033970901"
down_revision: str | Sequence[str] | None = "5dbd2c0c0e31"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "recommendation_impressions",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("job_id", sa.BigInteger(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("ranking", sa.Text(), nullable=False),
        sa.Column("personalised", sa.Boolean(), nullable=False),
        sa.Column(
            "shown_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint(
            "ranking IN ('vector', 'weighted')",
            name=op.f("ck_recommendation_impressions_ranking_allowed"),
        ),
        sa.CheckConstraint(
            "position >= 1", name=op.f("ck_recommendation_impressions_position_positive")
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["jobs.id"],
            name=op.f("fk_recommendation_impressions_job_id_jobs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_recommendation_impressions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendation_impressions")),
    )
    op.create_index(
        "ix_recommendation_impressions_user_id_shown_at",
        "recommendation_impressions",
        ["user_id", "shown_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_recommendation_impressions_user_id_shown_at", table_name="recommendation_impressions"
    )
    op.drop_table("recommendation_impressions")
