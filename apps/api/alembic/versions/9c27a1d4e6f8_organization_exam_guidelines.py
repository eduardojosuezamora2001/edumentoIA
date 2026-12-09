"""Store versioned, organization-level written exam guidelines."""

import sqlalchemy as sa

from alembic import op

revision = "9c27a1d4e6f8"
down_revision = "8f07d3c2b51e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organization_exam_guidelines",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("governing_organizations.id"),
            nullable=False,
        ),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("object_key", sa.String(300), nullable=False, unique=True),
        sa.Column(
            "published_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("organization_id", "number"),
        sa.CheckConstraint("number > 0 AND size > 0"),
    )
    op.create_index(
        "ix_organization_exam_guidelines_organization_id",
        "organization_exam_guidelines",
        ["organization_id"],
    )
    op.create_index(
        "uq_organization_exam_guidelines_active",
        "organization_exam_guidelines",
        ["organization_id"],
        unique=True,
        postgresql_where=sa.text("retired_at IS NULL"),
    )
    op.execute("ALTER TABLE organization_exam_guidelines ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON TABLE organization_exam_guidelines FROM PUBLIC, anon, authenticated, service_role"
    )
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission)
        SELECT id, 'regulations:publish' FROM roles
        WHERE scope_type = 'organization' AND name = 'mep_central'
        ON CONFLICT DO NOTHING
        """
    )


def downgrade() -> None:
    raise RuntimeError("Downgrade would erase published MEP assessment guidelines")
