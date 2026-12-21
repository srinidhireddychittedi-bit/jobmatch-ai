"""agent sessions: summary position, a lock against parallel turns, repeat-safe messages

Revision ID: ab60e12f6295
Revises: ff1033970901
Create Date: 2026-12-21 11:35:21.642566

Drafted with `alembic revision --autogenerate`, then reviewed by hand.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "ab60e12f6295"
down_revision: str | Sequence[str] | None = "ff1033970901"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("agent_messages", sa.Column("client_message_id", sa.Text(), nullable=True))
    op.create_unique_constraint(
        op.f("uq_agent_messages_session_id_client_message_id"),
        "agent_messages",
        ["session_id", "client_message_id"],
    )
    op.add_column("agent_sessions", sa.Column("summarized_until_id", sa.BigInteger()))
    op.add_column("agent_sessions", sa.Column("busy_until", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("agent_sessions", "busy_until")
    op.drop_column("agent_sessions", "summarized_until_id")
    op.drop_constraint(
        op.f("uq_agent_messages_session_id_client_message_id"), "agent_messages", type_="unique"
    )
    op.drop_column("agent_messages", "client_message_id")
