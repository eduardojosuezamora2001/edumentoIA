"""Support explicit MEP territorial grants and regional proposals."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "5e1c8a4d2b73"
down_revision = "9d7e2b4a6f31"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.create_unique_constraint(
        "uq_org_membership_owner", "organization_memberships", ["id", "organization_id"]
    )
    op.create_table(
        "mep_territorial_grants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("profile", sa.String(length=60), nullable=False),
        sa.Column("regional_directorate_id", sa.Uuid(), nullable=True),
        sa.Column("circuit_id", sa.Uuid(), nullable=True),
        sa.Column("granted_by", sa.Uuid(), nullable=False),
        sa.Column("evidence_ref", sa.String(length=1000), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by", sa.Uuid(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(profile = 'mep_central' AND regional_directorate_id IS NULL AND circuit_id IS NULL) OR (profile = 'mep_regional' AND regional_directorate_id IS NOT NULL AND circuit_id IS NULL) OR (profile = 'mep_circuit' AND regional_directorate_id IS NULL AND circuit_id IS NOT NULL)",
            name="ck_mep_grant_scope",
        ),
        sa.CheckConstraint(
            "(revoked_at IS NULL) = (revoked_by IS NULL)",
            name="ck_mep_grant_revocation",
        ),
        sa.CheckConstraint("expires_at > starts_at", name="ck_mep_grant_validity"),
        sa.ForeignKeyConstraint(
            ["circuit_id", "organization_id"],
            ["educational_circuits.id", "educational_circuits.organization_id"],
            name="fk_mep_grant_circuit",
        ),
        sa.ForeignKeyConstraint(
            ["granted_by"],
            ["profiles.id"],
        ),
        sa.ForeignKeyConstraint(
            ["membership_id", "organization_id"],
            ["organization_memberships.id", "organization_memberships.organization_id"],
            name="fk_mep_grant_membership",
        ),
        sa.ForeignKeyConstraint(
            ["regional_directorate_id", "organization_id"],
            [
                "regional_education_directorates.id",
                "regional_education_directorates.organization_id",
            ],
            name="fk_mep_grant_region",
        ),
        sa.ForeignKeyConstraint(
            ["revoked_by"],
            ["profiles.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "organization_id", name="uq_mep_grant_owner"),
    )
    op.create_index(
        "ix_mep_grant_circuit",
        "mep_territorial_grants",
        ["circuit_id", "organization_id"],
        unique=False,
    )
    op.create_index(
        "ix_mep_grant_member",
        "mep_territorial_grants",
        ["membership_id", "organization_id"],
        unique=False,
    )
    op.create_index(
        "ix_mep_grant_region",
        "mep_territorial_grants",
        ["regional_directorate_id", "organization_id"],
        unique=False,
    )
    op.create_table(
        "mep_territorial_proposals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("grant_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("origin_assignment_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.String(length=1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.Uuid(), nullable=True),
        sa.Column("resolution_reason", sa.String(length=1000), nullable=True),
        sa.Column("result_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "(status = 'pending' AND resolved_by IS NULL AND resolved_at IS NULL AND result_id IS NULL) OR (status = 'approved' AND resolved_by IS NOT NULL AND resolved_at IS NOT NULL AND result_id IS NOT NULL) OR (status = 'rejected' AND resolved_by IS NOT NULL AND resolved_at IS NOT NULL AND result_id IS NULL)",
            name="ck_mep_proposal_resolution",
        ),
        sa.CheckConstraint(
            "kind IN ('register','assign','director')", name="ck_mep_proposal_kind"
        ),
        sa.ForeignKeyConstraint(
            ["grant_id", "organization_id"],
            ["mep_territorial_grants.id", "mep_territorial_grants.organization_id"],
            name="fk_mep_proposal_grant",
        ),
        sa.ForeignKeyConstraint(
            ["origin_assignment_id"],
            ["institution_circuit_assignments.id"],
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by"],
            ["profiles.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_mep_proposal_grant",
        "mep_territorial_proposals",
        ["grant_id", "organization_id"],
        unique=False,
    )
    op.create_index(
        "ix_mep_proposal_queue",
        "mep_territorial_proposals",
        ["organization_id", "status", "created_at"],
        unique=False,
    )

    for table in ("mep_territorial_grants", "mep_territorial_proposals"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"REVOKE ALL ON TABLE {table} FROM PUBLIC, anon, authenticated, service_role"
        )

    roles = sa.table(
        "roles",
        sa.column("id", sa.Uuid()),
        sa.column("scope_type", sa.String()),
        sa.column("name", sa.String()),
    )
    permissions = sa.table(
        "role_permissions",
        sa.column("role_id", sa.Uuid()),
        sa.column("permission", sa.String()),
    )
    definitions = {
        "mep_central": (
            "institutions:read",
            "institutions:create",
            "institutions:assign_director",
            "institutions:suspend",
            "institutions:archive",
            "mep:manage_grants",
            "mep:review_proposals",
            "mep:assign_circuit",
        ),
        "mep_regional": ("institutions:read", "mep:propose"),
        "mep_circuit": ("institutions:read",),
    }
    for name, allowed in definitions.items():
        role_id = uuid.uuid5(
            uuid.NAMESPACE_URL, f"edumentor.ai/roles/organization/{name}"
        )
        op.bulk_insert(
            roles, [{"id": role_id, "scope_type": "organization", "name": name}]
        )
        op.bulk_insert(
            permissions,
            [{"role_id": role_id, "permission": permission} for permission in allowed],
        )


def downgrade() -> None:
    raise RuntimeError("Downgrade would erase territorial grants and proposal history")
