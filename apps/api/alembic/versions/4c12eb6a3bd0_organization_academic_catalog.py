"""Add an organization catalog and pin its references to classrooms."""

import sqlalchemy as sa

from alembic import op

revision = "4c12eb6a3bd0"
down_revision = "15f6c2c0a9d7"


def upgrade() -> None:
    op.create_table(
        "organization_academic_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("governing_organizations.id"),
            nullable=False,
        ),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.UniqueConstraint("organization_id", "code"),
        sa.CheckConstraint("kind IN ('subject','course','specialty')"),
    )
    op.create_table(
        "organization_academic_references",
        sa.Column(
            "item_id",
            sa.Uuid(),
            sa.ForeignKey("organization_academic_items.id"),
            primary_key=True,
        ),
        sa.Column("level_position", sa.Integer(), primary_key=True),
        sa.Column(
            "version_id",
            sa.Uuid(),
            sa.ForeignKey("curriculum_document_versions.id"),
            nullable=False,
        ),
        sa.CheckConstraint("level_position >= 0"),
    )
    op.create_table(
        "catalog_classrooms",
        sa.Column("group_id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column(
            "item_id",
            sa.Uuid(),
            sa.ForeignKey("organization_academic_items.id"),
            nullable=False,
        ),
        sa.Column(
            "version_id", sa.Uuid(), sa.ForeignKey("curriculum_document_versions.id")
        ),
        sa.ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
    )
    op.add_column("subjects", sa.Column("organization_item_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_subject_catalog_item",
        "subjects",
        "organization_academic_items",
        ["organization_item_id"],
        ["id"],
    )
    op.create_unique_constraint(
        "uq_subject_catalog_item",
        "subjects",
        ["institution_id", "organization_item_id"],
    )
    op.create_index("ix_subject_catalog_item", "subjects", ["organization_item_id"])
    op.create_index(
        "ix_organization_academic_references_version_id",
        "organization_academic_references",
        ["version_id"],
    )
    op.create_index("ix_catalog_classrooms_item_id", "catalog_classrooms", ["item_id"])
    op.create_index(
        "ix_catalog_classrooms_version_id", "catalog_classrooms", ["version_id"]
    )
    for table in (
        "organization_academic_items",
        "organization_academic_references",
        "catalog_classrooms",
    ):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"REVOKE ALL ON TABLE {table} FROM PUBLIC, anon, authenticated, service_role"
        )
    op.execute("""
        INSERT INTO role_permissions (role_id, permission)
        SELECT id, 'academic_catalog:manage' FROM roles
        WHERE scope_type = 'organization' AND name = 'authority'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Downgrade would erase catalog provenance and classroom reference history"
    )
