"""Add optional display names to user profiles."""

import sqlalchemy as sa

from alembic import op

revision = "2af971d41b62"
down_revision = "6c8e2a1f9b47"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("profiles", sa.Column("display_name", sa.String(160), nullable=True))


def downgrade() -> None:
    op.drop_column("profiles", "display_name")
