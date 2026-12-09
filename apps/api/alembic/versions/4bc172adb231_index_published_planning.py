"""Queue published planning versions and store their classified fragments."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY

from alembic import op

revision = "4bc172adb231"
down_revision = "9c27a1d4e6f8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "catalog_regulations",
        sa.Column(
            "index_status", sa.String(16), nullable=False, server_default="queued"
        ),
    )
    op.add_column(
        "catalog_regulations",
        sa.Column("index_attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("catalog_regulations", sa.Column("index_token", sa.Uuid()))
    op.add_column(
        "catalog_regulations",
        sa.Column(
            "index_available_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_check_constraint(
        "ck_catalog_regulation_index_status",
        "catalog_regulations",
        "index_status IN ('queued','running','ready','needs_review','failed')",
    )
    op.create_index(
        "ix_catalog_regulations_pending_index",
        "catalog_regulations",
        ["index_available_at"],
        postgresql_where=sa.text(
            "retired_at IS NULL AND index_status IN ('queued','running')"
        ),
    )
    op.create_table(
        "catalog_planning_fragments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "regulation_id",
            sa.Uuid(),
            sa.ForeignKey("catalog_regulations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("section", sa.String(300), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("grades", ARRAY(sa.Integer()), nullable=False),
        sa.Column("keywords", ARRAY(sa.Text()), nullable=False),
        sa.Column("scope_page", sa.Integer()),
        sa.Column("scope_quote", sa.Text()),
    )
    op.create_index(
        "ix_catalog_planning_fragments_regulation_id",
        "catalog_planning_fragments",
        ["regulation_id"],
    )
    op.execute("ALTER TABLE catalog_planning_fragments ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON catalog_planning_fragments FROM PUBLIC, anon, authenticated, service_role"
    )


def downgrade() -> None:
    op.drop_table("catalog_planning_fragments")
    op.drop_index(
        "ix_catalog_regulations_pending_index", table_name="catalog_regulations"
    )
    op.drop_constraint(
        "ck_catalog_regulation_index_status", "catalog_regulations", type_="check"
    )
    for column in (
        "index_available_at",
        "index_token",
        "index_attempts",
        "index_status",
    ):
        op.drop_column("catalog_regulations", column)
