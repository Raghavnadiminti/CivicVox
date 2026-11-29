"""Create complaint and complaint sequence tables.

Revision ID: 20261129_create_complaints
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "20261129_create_complaints"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "complaint_sequences",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("year"),
    )
    op.create_table(
        "complaints",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_id", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("location", sa.String(length=300), nullable=False),
        sa.Column("landmark", sa.String(length=300), nullable=False),
        sa.Column("citizen_name", sa.String(length=120), nullable=True),
        sa.Column("citizen_phone", sa.String(length=25), nullable=True),
        sa.Column("preferred_language", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("dedup_hash", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("complaint_id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_complaints_complaint_id", "complaints", ["complaint_id"])
    op.create_index("ix_complaints_category", "complaints", ["category"])
    op.create_index("ix_complaints_preferred_language", "complaints", ["preferred_language"])
    op.create_index("ix_complaints_status", "complaints", ["status"])
    op.create_index("ix_complaints_dedup_hash", "complaints", ["dedup_hash"])


def downgrade() -> None:
    op.drop_table("complaints")
    op.drop_table("complaint_sequences")
