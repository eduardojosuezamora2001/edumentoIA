"""Publish organization curriculum regulations.

Revision ID: c9a4d520be73
Revises: 4c12eb6a3bd0
"""

import sqlalchemy as sa

from alembic import op

revision = "c9a4d520be73"
down_revision = "4c12eb6a3bd0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "catalog_regulations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "item_id",
            sa.Uuid(),
            sa.ForeignKey("organization_academic_items.id"),
            nullable=False,
        ),
        sa.Column("level_position", sa.Integer(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("evidence_ref", sa.String(1000), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column(
            "published_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("item_id", "level_position", "number"),
        sa.CheckConstraint("level_position >= 0 AND number > 0 AND size > 0"),
    )
    op.execute("ALTER TABLE catalog_regulations ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON TABLE catalog_regulations FROM PUBLIC, anon, authenticated, service_role"
    )
    op.execute("""
        INSERT INTO role_permissions (role_id, permission)
        SELECT id, 'academic_catalog:publish_regulation' FROM roles
        WHERE scope_type = 'organization' AND name = 'authority'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    raise RuntimeError("Downgrade would erase published regulations")
