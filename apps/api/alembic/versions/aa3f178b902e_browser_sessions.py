"""Server-side browser sessions."""

import sqlalchemy as sa

from alembic import op

revision = "aa3f178b902e"
down_revision = "6b8f4a2c9d10"


def upgrade() -> None:
    op.create_table(
        "browser_sessions",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("access_token", sa.Text(), nullable=False),
        sa.Column("refresh_token", sa.Text(), nullable=False),
        sa.Column("refresh_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idle_until", sa.DateTime(timezone=True), nullable=False),
        schema="public",
    )
    op.create_index(
        "ix_browser_sessions_expiry",
        "browser_sessions",
        ["expires_at"],
        schema="public",
    )
    op.execute("ALTER TABLE public.browser_sessions ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON public.browser_sessions FROM PUBLIC, anon, authenticated, service_role"
    )


def downgrade() -> None:
    op.drop_table("browser_sessions", schema="public")
