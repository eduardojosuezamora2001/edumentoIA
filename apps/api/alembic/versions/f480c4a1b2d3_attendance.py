"""Class sessions, attendance, immutable corrections and justifications."""

import sqlalchemy as sa

from alembic import op

revision = "f480c4a1b2d3"
down_revision = "eee9b5e4d5b9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_enrollments_id_group_institution",
        "enrollments",
        ["id", "group_id", "institution_id"],
    )
    op.create_table(
        "class_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("occurs_on", sa.Date(), nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column(
            "created_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        sa.UniqueConstraint("id", "group_id", "institution_id"),
        sa.UniqueConstraint("group_id", "occurs_on", "label"),
    )
    op.create_index(
        "ix_class_sessions_group_date", "class_sessions", ["group_id", "occurs_on"]
    )
    op.create_table(
        "attendance_entries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("observation", sa.String(500), nullable=False),
        sa.Column(
            "recorded_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id", "group_id", "institution_id"],
            [
                "class_sessions.id",
                "class_sessions.group_id",
                "class_sessions.institution_id",
            ],
        ),
        sa.ForeignKeyConstraint(
            ["enrollment_id", "group_id", "institution_id"],
            ["enrollments.id", "enrollments.group_id", "enrollments.institution_id"],
        ),
        sa.UniqueConstraint("session_id", "enrollment_id"),
        sa.UniqueConstraint("id", "institution_id"),
        sa.CheckConstraint("status IN ('present','absent','late')"),
    )
    op.create_index(
        "ix_attendance_entries_enrollment", "attendance_entries", ["enrollment_id"]
    )
    op.create_table(
        "attendance_revisions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column("entry_id", sa.Uuid(), nullable=False),
        sa.Column("old_status", sa.String(20), nullable=False),
        sa.Column("new_status", sa.String(20), nullable=False),
        sa.Column("old_observation", sa.String(500), nullable=False),
        sa.Column("new_observation", sa.String(500), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column(
            "changed_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["entry_id", "institution_id"],
            ["attendance_entries.id", "attendance_entries.institution_id"],
        ),
        sa.CheckConstraint("old_status IN ('present','absent','late')"),
        sa.CheckConstraint("new_status IN ('present','absent','late')"),
    )
    op.create_index(
        "ix_attendance_revisions_entry",
        "attendance_revisions",
        ["entry_id", "changed_at"],
    )
    op.create_table(
        "attendance_justifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column("entry_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "submitted_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_by", sa.Uuid(), sa.ForeignKey("profiles.id")),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decision_reason", sa.String(500)),
        sa.ForeignKeyConstraint(
            ["entry_id", "institution_id"],
            ["attendance_entries.id", "attendance_entries.institution_id"],
        ),
        sa.UniqueConstraint("entry_id"),
        sa.CheckConstraint("status IN ('submitted','accepted','rejected')"),
    )
    for table in (
        "class_sessions",
        "attendance_entries",
        "attendance_revisions",
        "attendance_justifications",
    ):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {table} FROM anon, authenticated")


def downgrade() -> None:
    raise RuntimeError("Attendance histories cannot be dropped by a routine downgrade")
