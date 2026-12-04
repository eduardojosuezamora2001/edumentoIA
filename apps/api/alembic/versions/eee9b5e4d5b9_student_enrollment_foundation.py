"""Institution-scoped student records and capacity-controlled enrollments."""

import sqlalchemy as sa

from alembic import op

revision = "eee9b5e4d5b9"
down_revision = "c34e2901ab67"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "students",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "student_institution_records",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column(
            "student_id", sa.Uuid(), sa.ForeignKey("students.id"), nullable=False
        ),
        sa.Column("linked_user_id", sa.Uuid(), sa.ForeignKey("profiles.id")),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("student_id", "institution_id"),
        sa.UniqueConstraint("id", "institution_id"),
        sa.UniqueConstraint("institution_id", "linked_user_id"),
        sa.CheckConstraint("status IN ('active','inactive','transferred')"),
    )
    op.create_index(
        "ix_student_records_name",
        "student_institution_records",
        ["institution_id", "display_name"],
    )
    op.create_table(
        "enrollments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column("record_id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
        ),
        sa.ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        sa.CheckConstraint("status IN ('active','withdrawn','transferred')"),
    )
    op.create_index(
        "ix_enrollments_group_active",
        "enrollments",
        ["group_id"],
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "uq_enrollments_active_record_group",
        "enrollments",
        ["record_id", "group_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    for table in ("students", "student_institution_records", "enrollments"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {table} FROM anon, authenticated")


def downgrade() -> None:
    # A downgrade would erase protected student histories.
    raise RuntimeError("Student records cannot be dropped by a routine downgrade")
