"""Preserve intervals when changing a section-to-group link."""

import sqlalchemy as sa

from alembic import op

revision = "15f6c2c0a9d7"
down_revision = "04e8fd29c6b1"


def upgrade() -> None:
    op.add_column("section_enrollment_origins", sa.Column("id", sa.Uuid()))
    op.add_column(
        "section_enrollment_origins",
        sa.Column("started_at", sa.DateTime(timezone=True)),
    )
    op.add_column(
        "section_enrollment_origins", sa.Column("ended_at", sa.DateTime(timezone=True))
    )
    op.execute("""
        UPDATE section_enrollment_origins AS origins
        SET id = gen_random_uuid(),
            started_at = greatest(memberships.started_at, enrollments.started_at),
            ended_at = least(memberships.ended_at, enrollments.ended_at)
        FROM section_memberships AS memberships, enrollments
        WHERE memberships.id = origins.membership_id AND enrollments.id = origins.enrollment_id
    """)
    op.alter_column("section_enrollment_origins", "id", nullable=False)
    op.alter_column("section_enrollment_origins", "started_at", nullable=False)
    op.drop_constraint(
        "section_enrollment_origins_pkey", "section_enrollment_origins", type_="primary"
    )
    op.create_primary_key(
        "section_enrollment_origins_pkey", "section_enrollment_origins", ["id"]
    )
    op.create_check_constraint(
        "ck_section_origin_dates",
        "section_enrollment_origins",
        "ended_at >= started_at",
    )
    op.create_index(
        "uq_active_section_origin",
        "section_enrollment_origins",
        ["membership_id", "enrollment_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
    )


def downgrade() -> None:
    raise RuntimeError(
        "Downgrade would erase effective-date intervals of section enrollment origins"
    )
