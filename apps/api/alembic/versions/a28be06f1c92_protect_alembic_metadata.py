"""Protect migration metadata from public API roles.

Revision ID: a28be06f1c92
Revises: 7daf86e91f7c
"""

from alembic import op

revision = "a28be06f1c92"
down_revision = "7daf86e91f7c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.alembic_version FROM anon, authenticated")


def downgrade() -> None:
    # Keep the security boundary when rolling back application schema changes.
    pass
