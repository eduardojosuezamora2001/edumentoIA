"""Keep one active official plan per catalog item."""

import sqlalchemy as sa

from alembic import op

revision = "8cc43fb21a90"
down_revision = "1ca956e741be"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "catalog_regulations", sa.Column("retired_at", sa.DateTime(timezone=True))
    )
    op.execute("""
        WITH ranked AS (
            SELECT id, row_number() OVER (
                PARTITION BY item_id ORDER BY published_at DESC, id
            ) AS position
            FROM catalog_regulations
        )
        UPDATE catalog_regulations AS publication SET retired_at = now()
        FROM ranked WHERE publication.id = ranked.id AND ranked.position > 1
    """)
    op.create_index(
        "uq_catalog_regulations_active_item",
        "catalog_regulations",
        ["item_id"],
        unique=True,
        postgresql_where=sa.text("retired_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_catalog_regulations_active_item", table_name="catalog_regulations"
    )
    op.drop_column("catalog_regulations", "retired_at")
