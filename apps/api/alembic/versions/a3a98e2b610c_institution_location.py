"""Add administrative location fields to institutions."""

import sqlalchemy as sa

from alembic import op

revision = "a3a98e2b610c"
down_revision = "94b6de203a18"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for name in ("province", "canton", "district"):
        op.add_column("institutions", sa.Column(name, sa.String(100), nullable=True))


def downgrade() -> None:
    for name in ("district", "canton", "province"):
        op.drop_column("institutions", name)
