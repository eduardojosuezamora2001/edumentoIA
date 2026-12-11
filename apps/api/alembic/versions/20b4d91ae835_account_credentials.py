"""Add account avatars and institution-issued credentials."""

import sqlalchemy as sa

from alembic import op

revision = "20b4d91ae835"
down_revision = "67a9c12fe480"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("profiles", sa.Column("avatar_key", sa.String(300)))
    op.create_table(
        "student_credentials",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "student_id", sa.Uuid(), sa.ForeignKey("students.id"), nullable=False
        ),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("issued_on", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
    )
    op.create_index(
        "ix_student_credentials_student", "student_credentials", ["student_id"]
    )
    op.execute("ALTER TABLE student_credentials ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON student_credentials FROM anon, authenticated")


def downgrade():
    op.drop_table("student_credentials")
    op.drop_column("profiles", "avatar_key")
