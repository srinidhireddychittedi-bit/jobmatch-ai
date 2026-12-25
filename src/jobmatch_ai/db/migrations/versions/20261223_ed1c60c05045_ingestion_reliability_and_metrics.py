"""ingestion checkpoints and dead letters, request and LLM metrics

Revision ID: ed1c60c05045
Revises: cd3bd580839a
Create Date: 2026-12-23 18:20:26.963712

Drafted with `alembic revision --autogenerate`, then reviewed by hand: the two check
constraints on ingest_runs were changed by hand (autogenerate doesn't detect them).
Downgrading turns 'abandoned' runs into 'failed' ones, so the old constraint holds again.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "ed1c60c05045"
down_revision: str | Sequence[str] | None = "cd3bd580839a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_STATUSES = "status IN ('running', 'succeeded', 'failed', 'skipped')"
NEW_STATUSES = "status IN ('running', 'succeeded', 'failed', 'skipped', 'abandoned')"
STAGES = "stage IN ('fetched', 'stored', 'expired', 'extracted', 'embedded', 'deduplicated')"


def upgrade() -> None:
    op.add_column("ingest_runs", sa.Column("stage", sa.Text(), nullable=True))
    op.add_column(
        "ingest_runs", sa.Column("skipped_dead", sa.Integer(), server_default="0", nullable=False)
    )
    op.drop_constraint(op.f("ck_ingest_runs_status_allowed"), "ingest_runs", type_="check")
    op.create_check_constraint(op.f("ck_ingest_runs_status_allowed"), "ingest_runs", NEW_STATUSES)
    op.create_check_constraint(op.f("ck_ingest_runs_stage_allowed"), "ingest_runs", STAGES)

    op.create_table(
        "ingest_dead_letters",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("task", sa.Text(), nullable=False),
        sa.Column("external_id", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text(), nullable=False),
        sa.Column("first_failed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_failed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dead_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "task IN ('store', 'extract')", name=op.f("ck_ingest_dead_letters_task_allowed")
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name=op.f("fk_ingest_dead_letters_source_id_sources"),
            ondelete="CASCADE",
        ),  # fmt: skip
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ingest_dead_letters")),
        sa.UniqueConstraint(
            "source_id",
            "task",
            "external_id",
            name=op.f("uq_ingest_dead_letters_source_id_task_external_id"),
        ),  # fmt: skip
    )
    op.create_table(
        "request_metrics",
        sa.Column("minute", sa.DateTime(timezone=True), nullable=False),
        sa.Column("route", sa.Text(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("status_class", sa.SmallInteger(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("latency_ms_sum", sa.Float(), nullable=False),
        sa.Column("buckets", postgresql.ARRAY(sa.Integer()), nullable=False),
        sa.PrimaryKeyConstraint(
            "minute", "route", "method", "status_class", name=op.f("pk_request_metrics")
        ),
    )
    op.create_table(
        "llm_usage",
        sa.Column("minute", sa.DateTime(timezone=True), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("calls", sa.Integer(), nullable=False),
        sa.Column("input_tokens", sa.BigInteger(), nullable=False),
        sa.Column("output_tokens", sa.BigInteger(), nullable=False),
        sa.Column("latency_ms_sum", sa.Float(), nullable=False),
        sa.Column("cost_usd", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.PrimaryKeyConstraint("minute", "purpose", "model", "outcome", name=op.f("pk_llm_usage")),
    )


def downgrade() -> None:
    op.drop_table("llm_usage")
    op.drop_table("request_metrics")
    op.drop_table("ingest_dead_letters")
    op.drop_constraint(op.f("ck_ingest_runs_stage_allowed"), "ingest_runs", type_="check")
    op.drop_constraint(op.f("ck_ingest_runs_status_allowed"), "ingest_runs", type_="check")
    op.execute("UPDATE ingest_runs SET status = 'failed' WHERE status = 'abandoned'")
    op.create_check_constraint(op.f("ck_ingest_runs_status_allowed"), "ingest_runs", OLD_STATUSES)
    op.drop_column("ingest_runs", "skipped_dead")
    op.drop_column("ingest_runs", "stage")
