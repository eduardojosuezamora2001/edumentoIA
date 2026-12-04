"""Add academic organization modes, cycles and sections."""

import sqlalchemy as sa

from alembic import op

revision = "c732bd940ea1"
down_revision = "aa3f178b902e"


def upgrade() -> None:
    op.add_column("education_programs", sa.Column("organization_mode", sa.String(20)))
    op.add_column(
        "education_programs",
        sa.Column(
            "allow_direct_enrollment",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.create_check_constraint(
        "ck_program_organization_mode",
        "education_programs",
        "organization_mode IN ('section_based','course_based','hybrid')",
    )
    op.create_check_constraint(
        "ck_program_direct_enrollment",
        "education_programs",
        "NOT allow_direct_enrollment OR coalesce(organization_mode IN ('course_based','hybrid'), false)",
    )
    op.create_table(
        "education_cycles",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("program_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["program_id", "institution_id"],
            ["education_programs.id", "education_programs.institution_id"],
            name="fk_cycle_program",
        ),
        sa.UniqueConstraint("id", "program_id", "institution_id"),
        sa.UniqueConstraint("program_id", "position"),
        sa.CheckConstraint("position > 0", name="ck_cycle_position"),
    )
    op.add_column("program_levels", sa.Column("cycle_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_level_cycle",
        "program_levels",
        "education_cycles",
        ["cycle_id", "program_id", "institution_id"],
        ["id", "program_id", "institution_id"],
    )
    op.create_index("ix_level_cycle", "program_levels", ["cycle_id"])
    op.create_foreign_key(
        "fk_program_subject_program",
        "program_subjects",
        "education_programs",
        ["program_id", "institution_id"],
        ["id", "institution_id"],
    )
    op.alter_column("program_subjects", "level_id", nullable=True)
    op.create_index(
        "uq_program_subject_without_level",
        "program_subjects",
        ["institution_id", "program_id", "subject_id"],
        unique=True,
        postgresql_where=sa.text("level_id IS NULL"),
    )
    op.create_table(
        "academic_sections",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("program_id", sa.Uuid(), nullable=False),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("level_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["period_id", "program_id", "institution_id"],
            [
                "academic_periods.id",
                "academic_periods.program_id",
                "academic_periods.institution_id",
            ],
            name="fk_section_period",
        ),
        sa.ForeignKeyConstraint(
            ["level_id", "program_id", "institution_id"],
            [
                "program_levels.id",
                "program_levels.program_id",
                "program_levels.institution_id",
            ],
            name="fk_section_level",
        ),
        sa.UniqueConstraint("id", "institution_id"),
        sa.UniqueConstraint("institution_id", "period_id", "level_id", "code"),
        sa.CheckConstraint("status IN ('active','archived')", name="ck_section_status"),
    )
    op.create_index("ix_section_level", "academic_sections", ["level_id"])
    op.create_table(
        "class_group_sections",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("section_id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("required", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["section_id", "institution_id"],
            ["academic_sections.id", "academic_sections.institution_id"],
            name="fk_section_group_section",
        ),
        sa.ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
            name="fk_section_group_group",
        ),
        sa.UniqueConstraint("section_id", "group_id"),
    )
    op.create_index("ix_section_group_group", "class_group_sections", ["group_id"])
    for table in ("education_cycles", "academic_sections", "class_group_sections"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"REVOKE ALL ON {table} FROM PUBLIC, anon, authenticated, service_role"
        )


def downgrade() -> None:
    raise RuntimeError(
        "Downgrade would discard academic configuration or reject ungraded courses"
    )
