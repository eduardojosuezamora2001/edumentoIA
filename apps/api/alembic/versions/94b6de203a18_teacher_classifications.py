"""Store teacher categories and specialties by organization."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "94b6de203a18"
down_revision = "84c0e9ad513b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mep_teacher_classifications",
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("governing_organizations.id"),
            primary_key=True,
        ),
        sa.Column(
            "profile_id", sa.Uuid(), sa.ForeignKey("profiles.id"), primary_key=True
        ),
        sa.Column("items", JSONB(), nullable=False),
    )
    op.execute("ALTER TABLE mep_teacher_classifications ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("mep_teacher_classifications")
