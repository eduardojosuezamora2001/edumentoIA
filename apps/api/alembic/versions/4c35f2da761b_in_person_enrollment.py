"""Store institution-scoped account activations outside the Data API."""

import sqlalchemy as sa

from alembic import op

revision = "4c35f2da761b"
down_revision = "3af102c4b569"


def upgrade():
    op.create_table(
        "enrollment_activations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column(
            "registrar_id", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("identity_number", sa.String(40), nullable=False),
        sa.Column("birth_date", sa.Date()),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("login_email", sa.String(254), nullable=False, unique=True),
        sa.Column("contact_email", sa.String(254), nullable=False),
        sa.Column("record_id", sa.Uuid(), unique=True),
        sa.Column("guardian_id", sa.Uuid()),
        sa.Column("relationship", sa.String(80)),
        sa.Column("evidence_ref", sa.String(1000)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_email_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("profiles.id")),
        sa.UniqueConstraint("id", "institution_id"),
        sa.UniqueConstraint("institution_id", "role", "identity_number"),
        sa.ForeignKeyConstraint(
            ["guardian_id", "institution_id"],
            ["enrollment_activations.id", "enrollment_activations.institution_id"],
        ),
        sa.ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
        ),
        sa.CheckConstraint(
            "(role = 'guardian' AND record_id IS NULL AND guardian_id IS NULL) OR "
            "(role = 'student' AND record_id IS NOT NULL)"
        ),
    )
    op.create_index(
        "ix_enrollment_activation_batch",
        "enrollment_activations",
        ["institution_id", "batch_id"],
    )
    op.create_index(
        "ix_enrollment_activation_guardian",
        "enrollment_activations",
        ["guardian_id", "institution_id"],
    )
    op.execute("ALTER TABLE public.enrollment_activations ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON public.enrollment_activations FROM PUBLIC, anon, authenticated, service_role"
    )


def downgrade():
    raise RuntimeError("Automatic downgrade would remove enrollment activation records")
