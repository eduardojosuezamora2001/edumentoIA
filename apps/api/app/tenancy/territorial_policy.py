import uuid

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql.elements import ColumnElement

from app.identity_access.models import OrganizationMembership, Role, RolePermission
from app.identity_access.policies import organization_permission_query
from app.tenancy.models import (
    EducationalCircuit,
    GoverningOrganization,
    Institution,
    InstitutionCircuitAssignment,
    RegionalEducationDirectorate,
)
from app.tenancy.territorial_models import TerritorialGrant

MANAGE_TERRITORY = "mep:manage_territory"
ACADEMIC_DIRECTORY = "mep:read_academic_directory"


def effective_assignment():
    timestamp = func.statement_timestamp()
    return and_(
        InstitutionCircuitAssignment.starts_at <= timestamp,
        or_(
            InstitutionCircuitAssignment.ends_at.is_(None),
            InstitutionCircuitAssignment.ends_at > timestamp,
        ),
    )


def live_grant():
    timestamp = func.statement_timestamp()
    return and_(
        TerritorialGrant.revoked_at.is_(None),
        TerritorialGrant.starts_at <= timestamp,
        or_(
            TerritorialGrant.expires_at.is_(None),
            TerritorialGrant.expires_at > timestamp,
        ),
    )


def grants_query(user_id: uuid.UUID, permission: str):
    owner = aliased(GoverningOrganization)
    return (
        select(TerritorialGrant.id)
        .select_from(TerritorialGrant)
        .join(
            OrganizationMembership,
            OrganizationMembership.id == TerritorialGrant.membership_id,
        )
        .join(owner, owner.id == TerritorialGrant.organization_id)
        .join(
            Role,
            and_(
                Role.name == TerritorialGrant.profile, Role.scope_type == "organization"
            ),
        )
        .join(RolePermission, RolePermission.role_id == Role.id)
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.status == "active",
            OrganizationMembership.verified_at.is_not(None),
            owner.status == "active",
            owner.organization_type == "MEP",
            RolePermission.permission == permission,
            live_grant(),
        )
    )


def circuit_in_scope():
    return or_(
        TerritorialGrant.profile == "mep_central",
        TerritorialGrant.regional_directorate_id
        == EducationalCircuit.regional_directorate_id,
        TerritorialGrant.circuit_id == EducationalCircuit.id,
    )


def academic_directory_grants(
    user_id: uuid.UUID, organization_id: uuid.UUID | ColumnElement[uuid.UUID]
):
    return grants_query(user_id, ACADEMIC_DIRECTORY).where(
        TerritorialGrant.organization_id == organization_id,
        TerritorialGrant.profile.in_(("mep_central", "mep_regional")),
    )


def legacy_organization_access(
    user_id: uuid.UUID, organization_id, permission: str, *, whole: bool = False
):
    query = organization_permission_query(user_id, permission).where(
        OrganizationMembership.organization_id == organization_id,
    )
    if whole:
        query = query.where(OrganizationMembership.jurisdiction.is_(None))
    return query


def regional_directory_access(user_id: uuid.UUID):
    region = RegionalEducationDirectorate
    legacy = legacy_organization_access(
        user_id, region.organization_id, "institutions:read", whole=True
    )
    assigned_circuit = (
        select(EducationalCircuit.id)
        .where(
            EducationalCircuit.id == TerritorialGrant.circuit_id,
            EducationalCircuit.regional_directorate_id == region.id,
        )
        .correlate(TerritorialGrant, region)
        .exists()
    )
    territorial = grants_query(user_id, "institutions:read").where(
        TerritorialGrant.organization_id == region.organization_id,
        or_(
            TerritorialGrant.profile == "mep_central",
            TerritorialGrant.regional_directorate_id == region.id,
            assigned_circuit,
        ),
    )
    return or_(
        legacy.correlate(region).exists(), territorial.correlate(region).exists()
    )


def circuit_directory_access(user_id: uuid.UUID):
    circuit = EducationalCircuit
    legacy = legacy_organization_access(
        user_id, circuit.organization_id, "institutions:read", whole=True
    )
    territorial = grants_query(user_id, "institutions:read").where(
        TerritorialGrant.organization_id == circuit.organization_id,
        circuit_in_scope(),
    )
    return or_(
        legacy.correlate(circuit).exists(), territorial.correlate(circuit).exists()
    )


def institution_authority_access(user_id: uuid.UUID, permission: str):
    territorial_history = (
        select(InstitutionCircuitAssignment.id)
        .where(
            InstitutionCircuitAssignment.institution_id == Institution.id,
            InstitutionCircuitAssignment.starts_at <= func.statement_timestamp(),
        )
        .correlate(Institution)
        .exists()
    )
    legacy = (
        organization_permission_query(user_id, permission)
        .where(
            OrganizationMembership.organization_id
            == Institution.governing_organization_id,
            ~territorial_history,
            or_(
                OrganizationMembership.jurisdiction.is_(None),
                OrganizationMembership.jurisdiction == Institution.jurisdiction,
            ),
        )
        .correlate(Institution)
        .exists()
    )
    return or_(legacy, territorial_authority_access(user_id, permission))


def territorial_authority_access(user_id: uuid.UUID, permission: str):
    current_scope = (
        select(InstitutionCircuitAssignment.id)
        .join(
            EducationalCircuit,
            EducationalCircuit.id == InstitutionCircuitAssignment.circuit_id,
        )
        .where(
            InstitutionCircuitAssignment.institution_id == Institution.id,
            InstitutionCircuitAssignment.organization_id
            == TerritorialGrant.organization_id,
            effective_assignment(),
            circuit_in_scope(),
        )
        .correlate(Institution, TerritorialGrant)
        .exists()
    )
    return (
        grants_query(user_id, permission)
        .where(
            TerritorialGrant.organization_id == Institution.governing_organization_id,
            or_(TerritorialGrant.profile == "mep_central", current_scope),
        )
        .correlate(Institution)
        .exists()
    )


async def require_institution_authority(
    session: AsyncSession,
    user_id: uuid.UUID,
    institution_id: uuid.UUID,
    permission: str,
) -> None:
    allowed = await session.scalar(
        select(Institution.id).where(
            Institution.id == institution_id,
            institution_authority_access(user_id, permission),
        )
    )
    if allowed is None:
        raise HTTPException(403, "Permission denied within the institution's scope")


async def require_central(
    session: AsyncSession,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
    permission: str,
) -> None:
    query = grants_query(user_id, permission).where(
        TerritorialGrant.organization_id == organization_id,
        TerritorialGrant.profile == "mep_central",
    )
    if (
        await session.scalar(query.with_for_update(read=True, of=TerritorialGrant))
        is None
    ):
        raise HTTPException(403, "Explicit central permission required")


async def require_proposal_scope(
    session: AsyncSession,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
    circuit_ids: set[uuid.UUID],
    grant_id: uuid.UUID | None = None,
) -> uuid.UUID:
    # All affected circuits must fit one grant. Permissions from separate grants cannot be combined.
    query = grants_query(user_id, "mep:propose").where(
        TerritorialGrant.organization_id == organization_id,
        TerritorialGrant.profile == "mep_regional",
    )
    for circuit_id in circuit_ids:
        query = query.where(
            select(EducationalCircuit.id)
            .where(
                EducationalCircuit.id == circuit_id,
                EducationalCircuit.organization_id == organization_id,
                circuit_in_scope(),
            )
            .correlate(TerritorialGrant)
            .exists()
        )
    if grant_id is not None:
        query = query.where(TerritorialGrant.id == grant_id)
    allowed = await session.scalar(
        query.order_by(TerritorialGrant.id).with_for_update(
            read=True, of=TerritorialGrant
        )
    )
    if allowed is None:
        raise HTTPException(403, "Outside the authorized regional scope")
    return allowed
