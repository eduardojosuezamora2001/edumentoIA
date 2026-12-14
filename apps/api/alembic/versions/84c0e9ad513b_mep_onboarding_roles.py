"""Allow institutional roles to be chosen during MEP account assignment."""

from alembic import op

revision = "84c0e9ad513b"
down_revision = "7a2b9c1d4e6f"
branch_labels = None
depends_on = None

TABLE = "mep_teacher_onboardings"
CONSTRAINT = "ck_mep_teacher_intended_role"


def upgrade() -> None:
    op.drop_constraint(CONSTRAINT, TABLE, type_="check")
    op.create_check_constraint(
        CONSTRAINT, TABLE, "intended_role IN ('teacher', 'administrator', 'director')"
    )


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT, TABLE, type_="check")
    op.execute("UPDATE mep_teacher_onboardings SET intended_role = 'teacher'")
    op.create_check_constraint(CONSTRAINT, TABLE, "intended_role = 'teacher'")
