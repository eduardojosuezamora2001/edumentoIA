"""Institution transfers and registered map coordinates."""

import sqlalchemy as sa

from alembic import op

revision = "3af102c4b569"
down_revision = "8cc43fb21a90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("institutions", sa.Column("map_coordinates", sa.String(64)))
    table = "student_institution_transfers"
    op.create_table(
        table,
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source_record_id", sa.Uuid(), nullable=False),
        sa.Column(
            "source_id", sa.Uuid(), sa.ForeignKey("institutions.id"), nullable=False
        ),
        sa.Column(
            "destination_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column(
            "guardian_link_id",
            sa.Uuid(),
            sa.ForeignKey("student_guardian_links.id"),
            nullable=False,
        ),
        sa.Column("section_id", sa.Uuid()),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column(
            "requested_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("evidence_ref", sa.String(1000), nullable=False),
        sa.Column("guardian_phone", sa.String(32)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_by", sa.Uuid(), sa.ForeignKey("profiles.id")),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decision_note", sa.String(1500)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["source_record_id", "source_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
        ),
        sa.ForeignKeyConstraint(
            ["section_id", "destination_id"],
            ["academic_sections.id", "academic_sections.institution_id"],
        ),
        sa.CheckConstraint("source_id <> destination_id"),
        sa.CheckConstraint(
            "status IN ('requested','awaiting_guardian_confirmation','completed','rejected','cancelled')"
        ),
    )
    op.create_index(
        "uq_student_transfer_open",
        table,
        ["source_record_id"],
        unique=True,
        postgresql_where=sa.text(
            "status IN ('requested','awaiting_guardian_confirmation')"
        ),
    )
    for scope in ("source", "destination", "guardian"):
        column = "guardian_link_id" if scope == "guardian" else f"{scope}_id"
        op.create_index(f"ix_student_transfer_{scope}", table, [column, "created_at"])
    op.execute("ALTER TABLE student_institution_transfers ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON student_institution_transfers FROM PUBLIC, anon, authenticated"
    )


def downgrade() -> None:
    raise RuntimeError(
        "Institution transfer history cannot be dropped by a routine downgrade"
    )
