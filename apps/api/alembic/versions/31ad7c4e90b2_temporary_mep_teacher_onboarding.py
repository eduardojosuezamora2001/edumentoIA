"""Add temporary MEP teacher onboarding without institutional membership."""

import sqlalchemy as sa

from alembic import op

revision = "31ad7c4e90b2"
down_revision = ("20b4d91ae835", "97815df9815c", "b4a5c6d7e8f9")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mep_teacher_onboardings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("identity_normalized", sa.String(length=40), nullable=False),
        sa.Column("birth_date", sa.Date(), nullable=False),
        sa.Column("personal_email", sa.String(length=254), nullable=False),
        sa.Column("login_email", sa.String(length=254), nullable=False),
        sa.Column("intended_role", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_email_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending_email','email_sent','email_failed','activated')",
            name="ck_mep_teacher_onboarding_status",
        ),
        sa.CheckConstraint(
            "intended_role = 'teacher'", name="ck_mep_teacher_intended_role"
        ),
        sa.ForeignKeyConstraint(["created_by"], ["profiles.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["governing_organizations.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["profiles.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("login_email"),
        sa.UniqueConstraint("organization_id", "identity_normalized"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(
        "ix_mep_teacher_onboarding_queue",
        "mep_teacher_onboardings",
        ["organization_id", "created_at"],
    )
    op.execute("ALTER TABLE mep_teacher_onboardings ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON mep_teacher_onboardings FROM anon, authenticated")


def downgrade() -> None:
    op.drop_index(
        "ix_mep_teacher_onboarding_queue", table_name="mep_teacher_onboardings"
    )
    op.drop_table("mep_teacher_onboardings")
