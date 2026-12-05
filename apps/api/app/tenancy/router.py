import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.pagination import decode_name_cursor, encode_name_cursor
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.models import (
    OrganizationMembership,
    Profile,
)
from app.identity_access.policies import (
    organization_permission_query,
    require_institution,
    require_platform,
)
from app.tenancy import repository, service
from app.tenancy.models import (
    AuditEvent,
    GoverningOrganization,
    Institution,
    InstitutionCircuitAssignment,
    OrganizationRequest,
)
from app.tenancy.schemas import (
    AuditEventOut,
    AuthorityIn,
    DirectorIn,
    DirectorQueueItem,
    EntityOut,
    InstitutionDetailOut,
    InstitutionDirectoryOut,
    InstitutionIn,
    InstitutionOut,
    InvitationAcceptIn,
    MyContextOut,
    OrganizationAdminOut,
    OrganizationIn,
    OrganizationRequestIn,
    OrganizationRequestOut,
    PlatformCapabilitiesOut,
    ProfileLookupIn,
    ProfileOut,
    StaffCapabilitiesOut,
    StaffInvitationIn,
    StaffInvitationOut,
    StaffOut,
    StaffStatusIn,
    StatusIn,
)
from app.tenancy.staff_access import list_staff_members, staff_access
from app.tenancy.territorial_models import TerritorialGrant
from app.tenancy.territorial_policy import (
    effective_assignment,
    grants_query,
    institution_authority_access,
)

SessionDep = Annotated[AsyncSession, Depends(get_session)]
UserDep = Annotated[CurrentUser, Depends(current_user)]
IdempotencyKey = Annotated[uuid.UUID, Header(alias="Idempotency-Key")]

router = APIRouter(prefix="/api/v1", tags=["institutional"])


@router.get("/me/context", response_model=MyContextOut)
async def my_context(session: SessionDep, user: UserDep):
    from app.tenancy.repository import visible_scopes

    organizations, institutions = await visible_scopes(session, user.id)
    return {"organizations": organizations, "institutions": institutions}


@router.get("/me/institution-directory", response_model=InstitutionDirectoryOut)
async def my_institution_directory(
    session: SessionDep,
    user: UserDep,
    organization_id: uuid.UUID | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: Literal["active", "pending_setup", "suspended", "archived"] | None = None,
    institution_type: Annotated[str | None, Query(max_length=80)] = None,
    cursor: Annotated[str | None, Query(min_length=1, max_length=2048)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    regional_directorate_id: uuid.UUID | None = None,
    circuit_id: uuid.UUID | None = None,
):
    rows = await repository.institution_directory(
        session,
        user.id,
        organization_id=organization_id,
        search=search.strip() if search else None,
        status=status,
        institution_type=institution_type.strip() if institution_type else None,
        after=decode_name_cursor(cursor) if cursor else None,
        limit=limit,
        regional_directorate_id=regional_directorate_id,
        circuit_id=circuit_id,
    )
    items = rows[:limit]
    next_cursor = (
        encode_name_cursor(items[-1]["name"], items[-1]["id"])
        if len(rows) > limit
        else None
    )
    return {"items": items, "next_cursor": next_cursor}


@router.get("/me/platform-capabilities", response_model=PlatformCapabilitiesOut)
async def platform_capabilities(session: SessionDep, user: UserDep):
    try:
        await require_platform(session, user.id, "organizations:verify")
    except HTTPException as error:
        if error.status_code != 403:
            raise
        return PlatformCapabilitiesOut(can_verify_organizations=False)
    return PlatformCapabilitiesOut(can_verify_organizations=True)


@router.post("/profiles/me", response_model=ProfileOut)
async def register_profile(session: SessionDep, user: UserDep):
    from app.tenancy.repository import ensure_profile

    async with session.begin():
        await ensure_profile(session, user.id, user.email)
    return {"id": user.id, "email": user.email}


@router.post("/organization-requests", response_model=EntityOut, status_code=201)
async def organization_request(
    data: OrganizationRequestIn, session: SessionDep, user: UserDep
):
    return await service.request_organization(session, user, data)


@router.get("/organization-requests", response_model=list[OrganizationRequestOut])
async def list_organization_requests(session: SessionDep, user: UserDep):
    await require_platform(session, user.id, "organizations:verify")
    return (
        await session.scalars(
            select(OrganizationRequest)
            .where(OrganizationRequest.status == "pending")
            .order_by(OrganizationRequest.id)
            .limit(100)
        )
    ).all()


@router.post("/organization-requests/{request_id}/approve", response_model=EntityOut)
async def approve_organization(
    request_id: uuid.UUID, session: SessionDep, user: UserDep
):
    return await service.approve_organization(session, user, request_id)


@router.post("/organization-requests/{request_id}/reject", response_model=EntityOut)
async def reject_organization(
    request_id: uuid.UUID, data: StatusIn, session: SessionDep, user: UserDep
):
    return await service.reject_organization(session, user, request_id, data.reason)


@router.post("/organizations", response_model=EntityOut, status_code=201)
async def register_organization(
    data: OrganizationIn, session: SessionDep, user: UserDep
):
    return await service.register_organization(session, user, data)


@router.get("/admin/organizations", response_model=list[OrganizationAdminOut])
async def list_admin_organizations(session: SessionDep, user: UserDep):
    await require_platform(session, user.id, "organizations:verify")
    return (
        await session.scalars(
            select(GoverningOrganization)
            .order_by(GoverningOrganization.created_at.desc())
            .limit(100)
        )
    ).all()


@router.post("/admin/profiles/lookup", response_model=ProfileOut)
async def lookup_admin_profile(
    data: ProfileLookupIn, session: SessionDep, user: UserDep
):
    await require_platform(session, user.id, "organizations:verify")
    profile = await session.scalar(
        select(Profile).where(Profile.email == data.email.strip().lower())
    )
    if profile is None:
        raise HTTPException(404, "Profile unavailable")
    return profile


@router.post("/organizations/{organization_id}/authorities", response_model=EntityOut)
async def grant_authority(
    organization_id: uuid.UUID, data: AuthorityIn, session: SessionDep, user: UserDep
):
    return await service.grant_authority(session, user, organization_id, data)


@router.post(
    "/organizations/{organization_id}/authorities/{membership_id}/revoke",
    response_model=EntityOut,
)
async def revoke_authority(
    organization_id: uuid.UUID,
    membership_id: uuid.UUID,
    session: SessionDep,
    user: UserDep,
):
    return await service.revoke_authority(session, user, organization_id, membership_id)


@router.post(
    "/organizations/{organization_id}/institutions",
    response_model=InstitutionOut,
    status_code=201,
)
async def create_institution(
    organization_id: uuid.UUID,
    data: InstitutionIn,
    creation_key: IdempotencyKey,
    session: SessionDep,
    user: UserDep,
):
    return await service.create_institution(
        session, user, organization_id, data, creation_key
    )


@router.get(
    "/organizations/{organization_id}/institutions", response_model=list[InstitutionOut]
)
async def list_institutions(
    organization_id: uuid.UUID,
    session: SessionDep,
    user: UserDep,
    unassigned: bool = False,
):
    legacy = (
        organization_permission_query(user.id, "institutions:read")
        .where(OrganizationMembership.organization_id == organization_id)
        .exists()
    )
    territorial = (
        grants_query(user.id, "institutions:read")
        .where(TerritorialGrant.organization_id == organization_id)
        .exists()
    )
    if not await session.scalar(select(legacy | territorial)):
        raise HTTPException(403, "Permission denied")
    query = (
        select(Institution)
        .where(
            Institution.governing_organization_id == organization_id,
            institution_authority_access(user.id, "institutions:read"),
        )
        .order_by(Institution.name, Institution.id)
    )
    if unassigned:
        assigned = (
            select(InstitutionCircuitAssignment.id)
            .where(
                InstitutionCircuitAssignment.institution_id == Institution.id,
                effective_assignment(),
            )
            .correlate(Institution)
            .exists()
        )
        query = query.where(~assigned)
    return (await session.scalars(query)).all()


@router.get("/institutions/{institution_id}", response_model=InstitutionDetailOut)
async def institution_detail(
    institution_id: uuid.UUID, session: SessionDep, user: UserDep
):
    detail = await repository.readable_institution_detail(
        session, institution_id, user.id
    )
    if detail is not None:
        return detail
    status = await session.scalar(
        select(Institution.status).where(Institution.id == institution_id)
    )
    if status not in ("active", "pending_setup"):
        raise HTTPException(404, "Institution unavailable")
    raise HTTPException(403, "Permission denied")


@router.post(
    "/institutions/{institution_id}/director-transfers",
    response_model=EntityOut,
    status_code=201,
)
async def request_director(
    institution_id: uuid.UUID, data: DirectorIn, session: SessionDep, user: UserDep
):
    return await service.request_director(session, user, institution_id, data)


@router.post("/director-transfers/{transfer_id}/accept", response_model=EntityOut)
async def accept_director(transfer_id: uuid.UUID, session: SessionDep, user: UserDep):
    return await service.accept_director(session, user, transfer_id)


@router.get("/me/director-transfers", response_model=list[DirectorQueueItem])
async def my_director_transfers(session: SessionDep, user: UserDep):
    return await service.director_queue(session, user)


@router.post("/director-transfers/{transfer_id}/approve", response_model=EntityOut)
async def approve_director(transfer_id: uuid.UUID, session: SessionDep, user: UserDep):
    return await service.approve_director(session, user, transfer_id)


@router.post("/director-transfers/{transfer_id}/execute", response_model=EntityOut)
async def execute_director(transfer_id: uuid.UUID, session: SessionDep, user: UserDep):
    return await service.execute_director(session, user, transfer_id)


@router.post(
    "/institutions/{institution_id}/staff-invitations",
    response_model=StaffInvitationOut,
    status_code=201,
)
async def invite_staff(
    institution_id: uuid.UUID,
    data: StaffInvitationIn,
    session: SessionDep,
    user: UserDep,
):
    invitation, token = await service.invite_staff(session, user, institution_id, data)
    return {"id": invitation.id, "status": invitation.status, "token": token}


@router.post("/staff-invitations/accept", response_model=EntityOut)
async def accept_staff(data: InvitationAcceptIn, session: SessionDep, user: UserDep):
    return await service.accept_staff(session, user, data.token)


@router.get("/institutions/{institution_id}/staff", response_model=list[StaffOut])
async def list_staff(institution_id: uuid.UUID, session: SessionDep, user: UserDep):
    return await list_staff_members(session, user.id, institution_id)


@router.get(
    "/institutions/{institution_id}/staff-capabilities",
    response_model=StaffCapabilitiesOut,
)
async def staff_capabilities(
    institution_id: uuid.UUID, session: SessionDep, user: UserDep
):
    access = await staff_access(session, user.id, institution_id)
    return StaffCapabilitiesOut(invite_roles=access.invite_roles)


@router.post(
    "/institutions/{institution_id}/staff/{membership_id}/revoke",
    response_model=EntityOut,
)
async def revoke_staff(
    institution_id: uuid.UUID,
    membership_id: uuid.UUID,
    session: SessionDep,
    user: UserDep,
):
    return await service.revoke_staff(session, user, institution_id, membership_id)


@router.patch(
    "/institutions/{institution_id}/staff/{membership_id}", response_model=EntityOut
)
async def change_staff_status(
    institution_id: uuid.UUID,
    membership_id: uuid.UUID,
    data: StaffStatusIn,
    session: SessionDep,
    user: UserDep,
):
    return await service.change_staff_status(
        session, user, institution_id, membership_id, data.status
    )


@router.post("/institutions/{institution_id}/suspend", response_model=InstitutionOut)
async def suspend_institution(
    institution_id: uuid.UUID,
    data: StatusIn,
    session: SessionDep,
    user: UserDep,
):
    return await service.transition_institution(
        session, user, institution_id, "suspended", data.reason
    )


@router.post("/institutions/{institution_id}/reactivate", response_model=InstitutionOut)
async def reactivate_institution(
    institution_id: uuid.UUID,
    data: StatusIn,
    session: SessionDep,
    user: UserDep,
):
    return await service.transition_institution(
        session, user, institution_id, "active", data.reason
    )


@router.post("/institutions/{institution_id}/archive", response_model=InstitutionOut)
async def archive_institution(
    institution_id: uuid.UUID,
    data: StatusIn,
    session: SessionDep,
    user: UserDep,
):
    return await service.transition_institution(
        session, user, institution_id, "archived", data.reason
    )


@router.get(
    "/institutions/{institution_id}/audit-events", response_model=list[AuditEventOut]
)
async def list_audit_events(
    institution_id: uuid.UUID, session: SessionDep, user: UserDep
):
    await require_institution(session, user.id, institution_id, "staff:read")
    events = (
        await session.scalars(
            select(AuditEvent)
            .where(AuditEvent.institution_id == institution_id)
            .order_by(AuditEvent.created_at.desc())
            .limit(100)
        )
    ).all()
    return [
        {
            "id": event.id,
            "action": event.action,
            "target_id": event.target_id,
            "created_at": event.created_at,
        }
        for event in events
    ]
