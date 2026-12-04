"""Add the MEP territorial hierarchy without assigning existing institutions."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ExcludeConstraint

from alembic import op

revision = "9d7e2b4a6f31"
down_revision = "7b3d1a90c2fe"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA extensions")
    op.execute(
        "SELECT set_config('search_path', current_setting('search_path') || ', ' || "
        "quote_ident(n.nspname), true) "
        "FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace "
        "WHERE e.extname = 'btree_gist'"
    )
    op.create_unique_constraint(
        "uq_organization_id_type",
        "governing_organizations",
        ["id", "organization_type"],
    )
    op.create_unique_constraint(
        "uq_institution_id_organization",
        "institutions",
        ["id", "governing_organization_id"],
    )
    op.create_table(
        "regional_education_directorates",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column(
            "organization_type", sa.String(20), server_default="MEP", nullable=False
        ),
        sa.Column("code", sa.String(80), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("source_ref", sa.String(1000)),
        sa.Column("source_verified_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "organization_type = 'MEP'", name="ck_regional_directorate_mep"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "organization_type"],
            ["governing_organizations.id", "governing_organizations.organization_type"],
            name="fk_regional_directorate_mep",
        ),
        sa.UniqueConstraint(
            "id", "organization_id", name="uq_regional_directorate_owner"
        ),
        sa.UniqueConstraint(
            "organization_id", "code", name="uq_regional_directorate_code"
        ),
    )
    op.create_table(
        "educational_circuits",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("regional_directorate_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(80), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("source_ref", sa.String(1000)),
        sa.Column("source_verified_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["regional_directorate_id", "organization_id"],
            [
                "regional_education_directorates.id",
                "regional_education_directorates.organization_id",
            ],
            name="fk_educational_circuit_directorate",
        ),
        sa.UniqueConstraint(
            "id", "organization_id", name="uq_educational_circuit_owner"
        ),
        sa.UniqueConstraint(
            "regional_directorate_id", "code", name="uq_educational_circuit_code"
        ),
    )
    op.create_table(
        "institution_circuit_assignments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("circuit_id", sa.Uuid(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True)),
        sa.Column("evidence_ref", sa.String(1000)),
        sa.CheckConstraint("ends_at > starts_at", name="ck_circuit_assignment_dates"),
        sa.ForeignKeyConstraint(
            ["institution_id", "organization_id"],
            ["institutions.id", "institutions.governing_organization_id"],
            name="fk_circuit_assignment_institution",
        ),
        sa.ForeignKeyConstraint(
            ["circuit_id", "organization_id"],
            ["educational_circuits.id", "educational_circuits.organization_id"],
            name="fk_circuit_assignment_circuit",
        ),
        ExcludeConstraint(
            ("institution_id", "="),
            (sa.func.tstzrange(sa.text("starts_at"), sa.text("ends_at"), "[)"), "&&"),
            name="excl_institution_circuit_period",
        ),
    )
    op.create_index(
        "ix_circuit_assignment_institution",
        "institution_circuit_assignments",
        ["institution_id", "starts_at"],
    )
    op.create_index(
        "ix_circuit_assignment_circuit",
        "institution_circuit_assignments",
        ["circuit_id", "organization_id"],
    )
    for table in (
        "regional_education_directorates",
        "educational_circuits",
        "institution_circuit_assignments",
    ):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"REVOKE ALL ON TABLE {table} FROM PUBLIC, anon, authenticated, service_role"
        )


def downgrade() -> None:
    raise RuntimeError("Downgrade would erase the MEP territorial assignment history")
