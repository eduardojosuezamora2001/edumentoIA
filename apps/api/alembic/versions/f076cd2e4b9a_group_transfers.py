"""Record direct group transfers without changing historical enrollment references."""

import sqlalchemy as sa

from alembic import op

revision = "f076cd2e4b9a"
down_revision = "e961a3f4c2b7"


def upgrade() -> None:
    op.create_table(
        "group_enrollment_transfers",
        sa.Column("source_id", sa.Uuid(), primary_key=True),
        sa.Column("destination_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("record_id", sa.Uuid(), nullable=False),
        sa.Column(
            "decided_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["source_id", "record_id", "institution_id"],
            ["enrollments.id", "enrollments.record_id", "enrollments.institution_id"],
        ),
        sa.ForeignKeyConstraint(
            ["destination_id", "record_id", "institution_id"],
            ["enrollments.id", "enrollments.record_id", "enrollments.institution_id"],
        ),
        sa.CheckConstraint(
            "source_id <> destination_id", name="ck_group_transfer_distinct"
        ),
    )
    op.create_index(
        "ix_group_transfer_destination",
        "group_enrollment_transfers",
        ["destination_id"],
    )
    op.execute("ALTER TABLE group_enrollment_transfers ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON group_enrollment_transfers FROM PUBLIC, anon, authenticated, service_role"
    )


def downgrade() -> None:
    raise RuntimeError("Downgrade would discard group transfer history")
