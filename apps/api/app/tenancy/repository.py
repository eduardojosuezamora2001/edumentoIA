import uuid
from collections.abc import Sequence

from sqlalchemy import and_, or_, select, tuple_
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.catalog_policy import CATALOG_PERMISSION
from app.identity_access.models import (
    DirectorAssignment,
    InstitutionMembership,
    InstitutionMembershipRole,
    OrganizationMembership,
    OrganizationMembershipRole,
    Profile,
    Role,
    RolePermission,
    now_utc,
)
from app.identity_access.policies import organization_permission_query
from app.tenancy.models import (
    AuditEvent,
    DirectorTransfer,
    EducationalCircuit,
    GoverningOrganization,
    Institution,
    InstitutionCircuitAssignment,
    RegionalEducationDirectorate,
)
from app.tenancy.territorial_models import TerritorialGrant
from app.tenancy.territorial_policy import (
    academic_directory_grants,
    effective_assignment,
    grants_query,
    institution_authority_access,
    live_grant,
    regional_directory_access,
    territorial_authority_access,
)


async def pending_director_transfers(
    session: AsyncSession, user_id: uuid.UUID, *, verified_candidate: bool
):
    can_assign = institution_authority_access(user_id, "institutions:assign_director")
    candidate = DirectorTransfer.candidate_user_id == user_id
    return (
        await session.execute(
            select(DirectorTransfer, Institution.name, can_assign.label("can_assign"))
            .join(Institution, Institution.id == DirectorTransfer.institution_id)
            .where(
                Institution.status.in_(("active", "pending_setup")),
                DirectorTransfer.status.in_(
                    ("awaiting_acceptance", "awaiting_approval", "approved")
                ),
                DirectorTransfer.expires_at > now_utc(),
                or_(can_assign, candidate) if verified_candidate else can_assign,
            )
            .order_by(DirectorTransfer.created_at.desc(), DirectorTransfer.id)
            .limit(100)
        )
    ).all()


async def visible_scopes(
    session: AsyncSession, user_id: uuid.UUID
) -> tuple[Sequence[RowMapping], Sequence[RowMapping]]:
    catalog_memberships = organization_permission_query(
        user_id, CATALOG_PERMISSION
    ).correlate(None)
    can_manage_catalog = and_(
        OrganizationMembership.jurisdiction.is_(None),
        OrganizationMembership.id.in_(catalog_memberships),
    )
    organizations = (
        (
            await session.execute(
                select(
                    GoverningOrganization.id,
                    GoverningOrganization.name,
                    GoverningOrganization.status,
                    GoverningOrganization.organization_type,
                    can_manage_catalog.label("can_manage_catalog"),
                    academic_directory_grants(
                        user_id, GoverningOrganization.id.expression
                    )
                    .correlate(GoverningOrganization)
                    .exists()
                    .label("can_read_academic_directory"),
                    grants_query(user_id, "mep:manage_teacher_onboarding")
                    .where(
                        TerritorialGrant.organization_id == GoverningOrganization.id,
                        TerritorialGrant.profile.in_(("mep_central", "mep_regional")),
                    )
                    .correlate(GoverningOrganization)
                    .exists()
                    .label("can_register_teachers"),
                )
                .join(
                    OrganizationMembership,
                    OrganizationMembership.organization_id == GoverningOrganization.id,
                )
                .where(
                    OrganizationMembership.user_id == user_id,
                    OrganizationMembership.status == "active",
                    OrganizationMembership.verified_at.is_not(None),
                    GoverningOrganization.status == "active",
                    or_(
                        select(OrganizationMembershipRole.membership_id)
                        .where(
                            OrganizationMembershipRole.membership_id
                            == OrganizationMembership.id
                        )
                        .exists(),
                        select(TerritorialGrant.id)
                        .where(
                            TerritorialGrant.membership_id == OrganizationMembership.id,
                            live_grant(),
                        )
                        .exists(),
                    ),
                )
                .order_by(GoverningOrganization.name, GoverningOrganization.id)
                .limit(100)
            )
        )
        .mappings()
        .all()
    )
    can_manage_academic = and_(
        Institution.status == "active",
        select(InstitutionMembershipRole.membership_id)
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .where(
            InstitutionMembershipRole.membership_id == InstitutionMembership.id,
            Role.scope_type == "institution",
            RolePermission.permission == "academic:manage",
        )
        .exists(),
    )
    membership_roles = (
        select(InstitutionMembershipRole.membership_id)
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .where(
            InstitutionMembershipRole.membership_id == InstitutionMembership.id,
            Role.scope_type == "institution",
        )
    )
    has_guardian_role = membership_roles.where(Role.name == "guardian").exists()
    has_other_role = membership_roles.where(Role.name != "guardian").exists()
    institutions = (
        (
            await session.execute(
                select(
                    Institution.id,
                    Institution.name,
                    Institution.status,
                    can_manage_academic.label("can_manage_academic"),
                    membership_roles.where(Role.name == "teacher")
                    .exists()
                    .label("has_teacher_role"),
                    has_guardian_role.label("has_guardian_role"),
                    and_(has_guardian_role, ~has_other_role).label("guardian_only"),
                )
                .join(
                    InstitutionMembership,
                    InstitutionMembership.institution_id == Institution.id,
                )
                .join(
                    GoverningOrganization,
                    GoverningOrganization.id == Institution.governing_organization_id,
                )
                .where(
                    InstitutionMembership.user_id == user_id,
                    InstitutionMembership.status == "active",
                    Institution.status.in_(("active", "pending_setup")),
                    GoverningOrganization.status == "active",
                )
                .order_by(Institution.name, Institution.id)
                .limit(100)
            )
        )
        .mappings()
        .all()
    )
    return organizations, institutions


async def ensure_profile(
    session: AsyncSession, user_id: uuid.UUID, email: str | None
) -> Profile:
    profile = await session.get(Profile, user_id)
    if profile is None:
        profile = Profile(id=user_id, email=email.lower() if email else None)
        session.add(profile)
        await session.flush()
    elif email and profile.email != email.lower():
        profile.email = email.lower()
    return profile


async def institution_membership(
    session: AsyncSession,
    institution_id: uuid.UUID,
    user_id: uuid.UUID,
    *,
    lock: bool = False,
) -> InstitutionMembership | None:
    query = select(InstitutionMembership).where(
        InstitutionMembership.institution_id == institution_id,
        InstitutionMembership.user_id == user_id,
    )
    return await session.scalar(query.with_for_update() if lock else query)


async def role_by_name(session: AsyncSession, scope_type: str, name: str) -> Role:
    role = await session.scalar(
        select(Role).where(Role.scope_type == scope_type, Role.name == name)
    )
    if role is None:
        raise RuntimeError(f"Missing role: {scope_type}/{name}; apply migrations")
    return role


def audit(
    session: AsyncSession,
    actor_id: uuid.UUID,
    action: str,
    *,
    organization_id: uuid.UUID | None = None,
    institution_id: uuid.UUID | None = None,
    target_id: uuid.UUID | None = None,
    reason: str | None = None,
) -> None:
    session.add(
        AuditEvent(
            actor_id=actor_id,
            action=action,
            organization_id=organization_id,
            institution_id=institution_id,
            target_id=target_id,
            reason=reason,
        )
    )


async def get_institution_for_update(
    session: AsyncSession, institution_id: uuid.UUID
) -> Institution | None:
    return await session.scalar(
        select(Institution).where(Institution.id == institution_id).with_for_update()
    )


async def circuit_for_organization(
    session: AsyncSession,
    organization_id: uuid.UUID,
    circuit_id: uuid.UUID,
) -> EducationalCircuit | None:
    return await session.scalar(
        select(EducationalCircuit).where(
            EducationalCircuit.id == circuit_id,
            EducationalCircuit.organization_id == organization_id,
        )
    )


async def current_circuit_assignment(
    session: AsyncSession,
    institution_id: uuid.UUID,
) -> InstitutionCircuitAssignment | None:
    return await session.scalar(
        select(InstitutionCircuitAssignment).where(
            InstitutionCircuitAssignment.institution_id == institution_id,
            effective_assignment(),
        )
    )


def direct_institution_access(user_id: uuid.UUID):
    return (
        select(InstitutionMembership.id)
        .where(
            InstitutionMembership.user_id == user_id,
            InstitutionMembership.institution_id == Institution.id,
            InstitutionMembership.status == "active",
        )
        .correlate(Institution)
        .exists()
    )


async def readable_institution_detail(
    session: AsyncSession,
    institution_id: uuid.UUID,
    user_id: uuid.UUID,
) -> RowMapping | None:
    director = (
        select(InstitutionMembership.user_id)
        .join(
            DirectorAssignment,
            DirectorAssignment.membership_id == InstitutionMembership.id,
        )
        .where(
            DirectorAssignment.institution_id == Institution.id,
            DirectorAssignment.ends_at.is_(None),
        )
        .correlate(Institution)
        .scalar_subquery()
    )
    available = Institution.status.in_(("active", "pending_setup"))
    query = (
        select(
            Institution.id,
            Institution.name,
            Institution.institution_type,
            Institution.status,
            Institution.governing_organization_id,
            director.label("director_user_id"),
            GoverningOrganization.name.label("organization_name"),
            RegionalEducationDirectorate.id.label("regional_directorate_id"),
            RegionalEducationDirectorate.name.label("regional_directorate_name"),
            EducationalCircuit.id.label("circuit_id"),
            EducationalCircuit.name.label("circuit_name"),
            and_(
                RegionalEducationDirectorate.id.is_not(None),
                regional_directory_access(user_id),
            ).label("can_browse_region"),
        )
        .join(
            GoverningOrganization,
            Institution.governing_organization_id == GoverningOrganization.id,
        )
        .outerjoin(
            InstitutionCircuitAssignment,
            and_(
                InstitutionCircuitAssignment.institution_id == Institution.id,
                effective_assignment(),
            ),
        )
        .outerjoin(
            EducationalCircuit,
            EducationalCircuit.id == InstitutionCircuitAssignment.circuit_id,
        )
        .outerjoin(
            RegionalEducationDirectorate,
            RegionalEducationDirectorate.id
            == EducationalCircuit.regional_directorate_id,
        )
        .where(
            Institution.id == institution_id,
            or_(
                and_(
                    available,
                    or_(
                        direct_institution_access(user_id),
                        institution_authority_access(user_id, "institutions:read"),
                    ),
                ),
                and_(
                    ~available,
                    territorial_authority_access(user_id, "institutions:read"),
                ),
            ),
        )
    )
    return (await session.execute(query)).mappings().one_or_none()


async def institution_directory(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    organization_id: uuid.UUID | None,
    search: str | None,
    status: str | None,
    institution_type: str | None,
    after: tuple[str, uuid.UUID] | None,
    limit: int,
    regional_directorate_id: uuid.UUID | None = None,
    circuit_id: uuid.UUID | None = None,
) -> Sequence[RowMapping]:
    direct_access = direct_institution_access(user_id)
    authority_access = institution_authority_access(user_id, "institutions:read")
    available = Institution.status.in_(("active", "pending_setup"))

    query = (
        select(
            Institution.id,
            Institution.name,
            Institution.status,
            Institution.governing_organization_id,
            Institution.institution_type,
            Institution.official_code,
            GoverningOrganization.name.label("organization_name"),
            EducationalCircuit.id.label("circuit_id"),
            EducationalCircuit.name.label("circuit_name"),
        )
        .join(
            GoverningOrganization,
            Institution.governing_organization_id == GoverningOrganization.id,
        )
        .outerjoin(
            InstitutionCircuitAssignment,
            and_(
                InstitutionCircuitAssignment.institution_id == Institution.id,
                effective_assignment(),
            ),
        )
        .outerjoin(
            EducationalCircuit,
            EducationalCircuit.id == InstitutionCircuitAssignment.circuit_id,
        )
        .where(
            GoverningOrganization.status == "active",
            territorial_authority_access(user_id, "institutions:read")
            if status in ("suspended", "archived")
            else and_(available, or_(direct_access, authority_access)),
        )
    )
    if organization_id is not None:
        query = query.where(Institution.governing_organization_id == organization_id)
    if search:
        query = query.where(
            or_(
                Institution.name.icontains(search, autoescape=True),
                Institution.official_code.icontains(search, autoescape=True),
            )
        )
    if status:
        query = query.where(Institution.status == status)
    if institution_type:
        query = query.where(
            Institution.institution_type.icontains(institution_type, autoescape=True)
        )
    if regional_directorate_id is not None:
        query = query.where(
            EducationalCircuit.regional_directorate_id == regional_directorate_id
        )
    if circuit_id is not None:
        query = query.where(EducationalCircuit.id == circuit_id)
    if after is not None:
        query = query.where(tuple_(Institution.name, Institution.id) > tuple_(*after))
    return (
        (
            await session.execute(
                query.order_by(Institution.name, Institution.id).limit(limit + 1)
            )
        )
        .mappings()
        .all()
    )
