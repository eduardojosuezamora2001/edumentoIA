"""Grant the verified MEP central role access to institutional administration."""

from alembic import op

revision = "46a7d218f5c3"
down_revision = "2c8e4a1f7b96"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO role_permissions (role_id, permission) "
        "SELECT id, 'mep:manage_institution_admin' FROM roles "
        "WHERE scope_type = 'organization' AND name = 'mep_central'"
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM role_permissions WHERE permission = 'mep:manage_institution_admin' "
        "AND role_id IN (SELECT id FROM roles WHERE scope_type = 'organization' "
        "AND name = 'mep_central')"
    )
