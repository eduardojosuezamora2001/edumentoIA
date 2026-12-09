"""Allow publishers to defer indexing a new planning document."""

from alembic import op

revision = "2ae05d4bf718"
down_revision = "4bc172adb231"
branch_labels = None
depends_on = None

CONSTRAINT = "ck_catalog_regulation_index_status"
TABLE = "catalog_regulations"


def upgrade() -> None:
    op.drop_constraint(CONSTRAINT, TABLE, type_="check")
    op.create_check_constraint(
        CONSTRAINT,
        TABLE,
        "index_status IN ('deferred','queued','running','ready','needs_review','failed')",
    )


def downgrade() -> None:
    op.execute(
        "UPDATE catalog_regulations SET index_status = 'queued' WHERE index_status = 'deferred'"
    )
    op.drop_constraint(CONSTRAINT, TABLE, type_="check")
    op.create_check_constraint(
        CONSTRAINT,
        TABLE,
        "index_status IN ('queued','running','ready','needs_review','failed')",
    )
