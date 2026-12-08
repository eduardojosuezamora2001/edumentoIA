"""Remove manual evidence text from onsite enrollment activations."""

import sqlalchemy as sa

from alembic import op

revision = "8f07d3c2b51e"
down_revision = "4c35f2da761b"


def upgrade():
    op.drop_column("enrollment_activations", "evidence_ref")


def downgrade():
    op.add_column(
        "enrollment_activations",
        sa.Column("evidence_ref", sa.String(1000), nullable=True),
    )
