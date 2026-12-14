"""Add simple teaching areas to MEP teacher profiles."""

import sqlalchemy as sa

from alembic import op
from sqlalchemy.dialects import postgresql

revision = "a4b7c92d130e"
down_revision = "a3a98e2b610c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "mep_teacher_classifications",
        sa.Column(
            "areas",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.alter_column("mep_teacher_classifications", "areas", server_default=None)


def downgrade() -> None:
    op.drop_column("mep_teacher_classifications", "areas")
