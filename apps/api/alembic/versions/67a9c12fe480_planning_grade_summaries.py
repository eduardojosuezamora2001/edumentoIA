"""Store summaries built from the existing grade-scoped planning index."""

import sqlalchemy as sa

from alembic import op

revision = "67a9c12fe480"
down_revision = "2ae05d4bf718"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "catalog_regulations", sa.Column("grade_summaries", sa.JSON(), nullable=True)
    )
    op.execute(
        "UPDATE catalog_regulations SET index_attempts = 0, index_available_at = now() WHERE retired_at IS NULL AND index_status = 'ready'"
    )


def downgrade() -> None:
    op.drop_column("catalog_regulations", "grade_summaries")
