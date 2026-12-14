"""Allow direct MEP teacher assignment to an institution."""

import sqlalchemy as sa

from alembic import op

revision = "7a2b9c1d4e6f"
down_revision = "31ad7c4e90b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "mep_teacher_onboardings",
        sa.Column("institution_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "mep_teacher_onboardings",
        sa.Column("institution_assigned_by", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_mep_teacher_onboarding_institution_owner",
        "mep_teacher_onboardings",
        "institutions",
        ["institution_id", "organization_id"],
        ["id", "governing_organization_id"],
    )
    op.create_foreign_key(
        "fk_mep_teacher_onboarding_institution_assigned_by",
        "mep_teacher_onboardings",
        "profiles",
        ["institution_assigned_by"],
        ["id"],
    )
    op.execute(
        "INSERT INTO role_permissions (role_id, permission) "
        "SELECT id, 'mep:manage_teacher_onboarding' FROM roles "
        "WHERE scope_type = 'organization' "
        "AND name IN ('mep_central', 'mep_regional') "
        "ON CONFLICT DO NOTHING"
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM role_permissions WHERE permission = 'mep:manage_teacher_onboarding' "
        "AND role_id IN (SELECT id FROM roles WHERE scope_type = 'organization' "
        "AND name IN ('mep_central', 'mep_regional'))"
    )
    op.drop_constraint(
        "fk_mep_teacher_onboarding_institution_assigned_by",
        "mep_teacher_onboardings",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_mep_teacher_onboarding_institution_owner",
        "mep_teacher_onboardings",
        type_="foreignkey",
    )
    op.drop_column("mep_teacher_onboardings", "institution_assigned_by")
    op.drop_column("mep_teacher_onboardings", "institution_id")
