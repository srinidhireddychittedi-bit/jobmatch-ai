"""profile embeddings

Revision ID: 5dbd2c0c0e31
Revises: cefd1db5a704
Create Date: 2026-12-20 21:57:22.423871

Drafted with `alembic revision --autogenerate`, then reviewed by hand.
"""

from collections.abc import Sequence

import pgvector.sqlalchemy  # noqa: F401  (autogenerate renders vector columns with this module)
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5dbd2c0c0e31"
down_revision: str | Sequence[str] | None = "cefd1db5a704"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "profile_embeddings",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("model_name", sa.Text(), nullable=False),
        sa.Column("embedding", pgvector.sqlalchemy.vector.VECTOR(dim=384), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "embedded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_profile_embeddings_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "model_name", name=op.f("pk_profile_embeddings")),
    )


def downgrade() -> None:
    op.drop_table("profile_embeddings")
