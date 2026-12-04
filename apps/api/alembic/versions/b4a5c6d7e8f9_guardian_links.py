"""Verified, institution-scoped guardian links with explicit access grants."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "b4a5c6d7e8f9"
down_revision = "f480c4a1b2d3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "student_guardian_links",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column("record_id", sa.Uuid(), nullable=False),
        sa.Column(
            "guardian_user_id", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("relationship_type", sa.String(80), nullable=False),
        sa.Column("evidence_ref", sa.String(1000), nullable=False),
        sa.Column("can_view_attendance", sa.Boolean(), nullable=False),
        sa.Column("can_view_grades", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "verified_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_by", sa.Uuid(), sa.ForeignKey("profiles.id")),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
        ),
        sa.UniqueConstraint("record_id", "guardian_user_id"),
        sa.CheckConstraint("status IN ('active','revoked')"),
    )
    op.create_index(
        "ix_guardian_links_user",
        "student_guardian_links",
        ["guardian_user_id", "institution_id", "status"],
    )
    op.execute("ALTER TABLE student_guardian_links ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON student_guardian_links FROM anon, authenticated")
    role_id = uuid.uuid4()
    op.execute(
        sa.text(
            "INSERT INTO roles (id, scope_type, name) "
            "VALUES (:id, 'institution', 'guardian')"
        ).bindparams(id=role_id)
    )
    op.execute(
        sa.text(
            "INSERT INTO role_permissions (role_id, permission) "
            "VALUES (:id, 'students:read_linked')"
        ).bindparams(id=role_id)
    )


def downgrade() -> None:
    raise RuntimeError("Guardian links cannot be dropped by a routine downgrade")
