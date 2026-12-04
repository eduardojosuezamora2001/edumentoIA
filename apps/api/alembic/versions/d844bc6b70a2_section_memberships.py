"""Track section membership and effective enrollment provenance."""

import sqlalchemy as sa

from alembic import op

revision = "d844bc6b70a2"
down_revision = "c732bd940ea1"


def upgrade() -> None:
    op.add_column(
        "enrollments",
        sa.Column(
            "manual_origin", sa.String(12), server_default="direct", nullable=True
        ),
    )
    op.create_check_constraint(
        "ck_enrollment_manual_origin",
        "enrollments",
        "manual_origin IN ('direct','special')",
    )
    op.create_unique_constraint(
        "uq_enrollment_record_scope",
        "enrollments",
        ["id", "record_id", "institution_id"],
    )
    op.create_unique_constraint(
        "uq_section_period_scope",
        "academic_sections",
        ["id", "period_id", "institution_id"],
    )
    op.create_table(
        "section_memberships",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("record_id", sa.Uuid(), nullable=False),
        sa.Column("section_id", sa.Uuid(), nullable=False),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("previous_id", sa.Uuid()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column(
            "assigned_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("group_choices", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
            name="fk_section_membership_student",
        ),
        sa.ForeignKeyConstraint(
            ["section_id", "period_id", "institution_id"],
            [
                "academic_sections.id",
                "academic_sections.period_id",
                "academic_sections.institution_id",
            ],
            name="fk_section_membership_section",
        ),
        sa.ForeignKeyConstraint(
            ["previous_id", "record_id", "institution_id"],
            [
                "section_memberships.id",
                "section_memberships.record_id",
                "section_memberships.institution_id",
            ],
            name="fk_section_membership_previous",
        ),
        sa.UniqueConstraint(
            "id",
            "record_id",
            "institution_id",
            name="uq_section_membership_record_scope",
        ),
        sa.UniqueConstraint("previous_id"),
        sa.CheckConstraint(
            "ended_at >= started_at", name="ck_section_membership_dates"
        ),
    )
    op.create_index(
        "uq_active_section_membership",
        "section_memberships",
        ["record_id", "period_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
    )
    op.create_index(
        "ix_section_membership_section", "section_memberships", ["section_id"]
    )
    op.create_table(
        "section_enrollment_origins",
        sa.Column("membership_id", sa.Uuid(), primary_key=True),
        sa.Column("enrollment_id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("record_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["membership_id", "record_id", "institution_id"],
            [
                "section_memberships.id",
                "section_memberships.record_id",
                "section_memberships.institution_id",
            ],
            name="fk_section_origin_membership",
        ),
        sa.ForeignKeyConstraint(
            ["enrollment_id", "record_id", "institution_id"],
            ["enrollments.id", "enrollments.record_id", "enrollments.institution_id"],
            name="fk_section_origin_enrollment",
        ),
    )
    op.create_index(
        "ix_section_origin_enrollment", "section_enrollment_origins", ["enrollment_id"]
    )
    for table in ("section_memberships", "section_enrollment_origins"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"REVOKE ALL ON {table} FROM PUBLIC, anon, authenticated, service_role"
        )


def downgrade() -> None:
    raise RuntimeError(
        "Downgrade would erase the source of section-derived enrollments"
    )
