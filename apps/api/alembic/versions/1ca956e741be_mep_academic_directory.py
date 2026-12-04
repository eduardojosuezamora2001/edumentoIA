"""Grant MEP central and regional profiles scoped academic directory read access."""

from alembic import op

revision = "1ca956e741be"
down_revision = "7ea61df093ab"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO role_permissions (role_id, permission) "
        "SELECT id, 'mep:read_academic_directory' FROM roles "
        "WHERE scope_type = 'organization' AND name IN ('mep_central', 'mep_regional')"
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM role_permissions WHERE permission = 'mep:read_academic_directory' "
        "AND role_id IN (SELECT id FROM roles WHERE scope_type = 'organization' "
        "AND name IN ('mep_central', 'mep_regional'))"
    )
