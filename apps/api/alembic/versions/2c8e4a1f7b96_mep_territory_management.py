"""Give explicit MEP central grants permission to create territorial units."""

from alembic import op

revision = "2c8e4a1f7b96"
down_revision = "5e1c8a4d2b73"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO role_permissions (role_id, permission) "
        "SELECT id, 'mep:manage_territory' FROM roles "
        "WHERE scope_type = 'organization' AND name = 'mep_central'"
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM role_permissions WHERE permission = 'mep:manage_territory' "
        "AND role_id IN (SELECT id FROM roles WHERE scope_type = 'organization' "
        "AND name = 'mep_central')"
    )
