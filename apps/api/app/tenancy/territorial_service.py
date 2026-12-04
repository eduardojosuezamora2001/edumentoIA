import json
import uuid
from collections.abc import Sequence

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity_access.auth import CurrentUser
from app.identity_access.models import OrganizationMembership, Profile, now_utc
from app.identity_access.policies import require_platform
from app.tenancy import repository, service
from app.tenancy.models import (
    GoverningOrganization,
    Institution,
    InstitutionCircuitAssignment,
    RegionalEducationDirectorate,
)
from app.tenancy.schemas import DirectorIn, InstitutionIn
from app.tenancy.territorial_models import TerritorialGrant, TerritorialProposal
from app.tenancy.territorial_policy import (
    effective_assignment,
    grants_query,
    live_grant,
    require_central,
    require_proposal_scope,
)
from app.tenancy.territorial_schemas import (
    AssignProposal,
    CircuitMoveIn,
    DirectorProposal,
    GrantIn,
    GrantOut,
    ProposalInput,
    RegisterProposal,
    ReviewIn,
    proposal_input_adapter,
)


async def require_grant_manager(
    session: AsyncSession,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
    *,
    central_only: bool,
) -> None:
    try:
        await require_platform(session, user_id, "organizations:verify")
    except HTTPException as error:
        if error.status_code != 403 or central_only:
            raise
        await require_central(session, user_id, organization_id, "mep:manage_grants")


async def grant_territory(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
    data: GrantIn,
) -> TerritorialGrant:
    async with session.begin():
        organization = await session.get(
            GoverningOrganization, organization_id, with_for_update=True
        )
        if (
            organization is None
            or organization.organization_type != "MEP"
            or organization.status != "active"
        ):
            raise HTTPException(404, "MEP organization unavailable")
        await require_grant_manager(
            session,
            user.id,
            organization_id,
            central_only=data.profile == "mep_central",
        )
        if data.user_id == user.id:
            raise HTTPException(403, "Self delegation forbidden")
        if await session.get(Profile, data.user_id) is None:
            raise HTTPException(404, "User must sign in first")
        if data.regional_directorate_id is not None:
            region = await session.get(
                RegionalEducationDirectorate, data.regional_directorate_id
            )
            if region is None or region.organization_id != organization_id:
                raise HTTPException(404, "Regional directorate unavailable")
        if (
            data.circuit_id is not None
            and await repository.circuit_for_organization(
                session,
                organization_id,
                data.circuit_id,
            )
            is None
        ):
            raise HTTPException(404, "Circuit unavailable")

        member = await session.scalar(
            select(OrganizationMembership)
            .where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == data.user_id,
            )
            .with_for_update()
        )
        timestamp = now_utc()
        if data.expires_at is not None and data.expires_at <= timestamp:
            raise HTTPException(422, "Expiry must be in the future")
        if member is None:
            member = OrganizationMembership(
                organization_id=organization_id,
                user_id=data.user_id,
                verified_at=timestamp,
                verified_by=user.id,
                evidence_ref=data.evidence_ref,
            )
            session.add(member)
            await session.flush()
        elif member.status != "active" or member.verified_at is None:
            raise HTTPException(
                409, "Organization membership must be independently verified and active"
            )
        if (
            await session.scalar(
                select(TerritorialGrant.id).where(
                    TerritorialGrant.membership_id == member.id,
                    TerritorialGrant.profile == data.profile,
                    TerritorialGrant.regional_directorate_id.is_not_distinct_from(
                        data.regional_directorate_id
                    ),
                    TerritorialGrant.circuit_id.is_not_distinct_from(data.circuit_id),
                    live_grant(),
                )
            )
            is not None
        ):
            raise HTTPException(
                409, "An active grant already exists for this profile and scope"
            )

        grant = TerritorialGrant(
            membership_id=member.id,
            organization_id=organization_id,
            granted_by=user.id,
            starts_at=timestamp,
            **data.model_dump(exclude={"user_id"}),
        )
        session.add(grant)
        await session.flush()
        repository.audit(
            session,
            user.id,
            "territory.grant_created",
            organization_id=organization_id,
            target_id=grant.id,
            reason=data.evidence_ref,
        )
    return grant


async def list_grants(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
) -> Sequence[GrantOut]:
    await require_grant_manager(session, user.id, organization_id, central_only=False)
    rows = (
        await session.execute(
            select(TerritorialGrant, OrganizationMembership.user_id)
            .join(
                OrganizationMembership,
                OrganizationMembership.id == TerritorialGrant.membership_id,
            )
            .where(
                TerritorialGrant.organization_id == organization_id,
            )
            .order_by(TerritorialGrant.starts_at.desc(), TerritorialGrant.id)
            .limit(100)
        )
    ).all()
    return [
        GrantOut.model_validate(grant).model_copy(update={"user_id": member_user_id})
        for grant, member_user_id in rows
    ]


async def revoke_grant(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
    grant_id: uuid.UUID,
    reason: str,
) -> TerritorialGrant:
    async with session.begin():
        # Lock the organization first, as grant creation does, to serialize privilege changes.
        await session.get(GoverningOrganization, organization_id, with_for_update=True)
        await require_grant_manager(
            session, user.id, organization_id, central_only=False
        )
        grant = await session.scalar(
            select(TerritorialGrant)
            .where(
                TerritorialGrant.organization_id == organization_id,
                TerritorialGrant.id == grant_id,
            )
            .with_for_update()
        )
        if grant is None:
            raise HTTPException(404, "Territorial grant unavailable")
        if grant.profile == "mep_central":
            await require_grant_manager(
                session, user.id, organization_id, central_only=True
            )
        member = await session.get(OrganizationMembership, grant.membership_id)
        if member is not None and member.user_id == user.id:
            raise HTTPException(403, "Self revocation forbidden")
        if grant.revoked_at is None:
            grant.revoked_at = now_utc()
            grant.revoked_by = user.id
            repository.audit(
                session,
                user.id,
                "territory.grant_revoked",
                organization_id=organization_id,
                target_id=grant.id,
                reason=reason,
            )
    return grant


async def scoped_institution_for_update(
    session: AsyncSession,
    organization_id: uuid.UUID,
    institution_id: uuid.UUID,
) -> Institution:
    institution = await session.scalar(
        select(Institution)
        .where(
            Institution.id == institution_id,
            Institution.governing_organization_id == organization_id,
            Institution.status.in_(("pending_setup", "active")),
        )
        .with_for_update()
    )
    if institution is None:
        raise HTTPException(404, "Institution unavailable")
    return institution


async def move_circuit_in_transaction(
    session: AsyncSession,
    user_id: uuid.UUID,
    institution: Institution,
    data: CircuitMoveIn,
) -> InstitutionCircuitAssignment:
    organization_id = institution.governing_organization_id
    if (
        await repository.circuit_for_organization(
            session, organization_id, data.circuit_id
        )
        is None
    ):
        raise HTTPException(404, "Circuit unavailable")
    current = await repository.current_circuit_assignment(session, institution.id)
    if current is not None and current.circuit_id == data.circuit_id:
        return current
    timestamp = now_utc()
    if current is not None:
        current.ends_at = timestamp
        await session.flush()
    updated = InstitutionCircuitAssignment(
        institution_id=institution.id,
        organization_id=organization_id,
        circuit_id=data.circuit_id,
        starts_at=timestamp,
        evidence_ref=data.reason,
    )
    session.add(updated)
    await session.flush()
    repository.audit(
        session,
        user_id,
        "territory.assignment_changed",
        organization_id=organization_id,
        institution_id=institution.id,
        target_id=updated.id,
        reason=json.dumps(
            {
                "reason": data.reason,
                "previous_circuit_id": str(current.circuit_id) if current else None,
                "new_circuit_id": str(data.circuit_id),
            },
            ensure_ascii=False,
        ),
    )
    return updated


async def assign_circuit(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
    institution_id: uuid.UUID,
    data: CircuitMoveIn,
) -> InstitutionCircuitAssignment:
    async with session.begin():
        await require_central(session, user.id, organization_id, "mep:assign_circuit")
        institution = await scoped_institution_for_update(
            session, organization_id, institution_id
        )
        return await move_circuit_in_transaction(session, user.id, institution, data)


async def proposal_scope(
    session: AsyncSession,
    organization_id: uuid.UUID,
    data: ProposalInput,
) -> tuple[Institution | None, uuid.UUID | None, set[uuid.UUID]]:
    if isinstance(data, RegisterProposal):
        return None, None, {data.institution.circuit_id}
    institution = await scoped_institution_for_update(
        session, organization_id, data.institution_id
    )
    current = await repository.current_circuit_assignment(session, institution.id)
    if current is None:
        raise HTTPException(403, "A verified territorial assignment is required")
    circuits = {current.circuit_id}
    if isinstance(data, AssignProposal):
        circuits.add(data.circuit_id)
    return institution, current.id, circuits


async def submit_proposal(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
    data: ProposalInput,
) -> TerritorialProposal:
    async with session.begin():
        if (
            await session.scalar(
                grants_query(user.id, "mep:propose").where(
                    TerritorialGrant.organization_id == organization_id,
                )
            )
            is None
        ):
            raise HTTPException(403, "Regional proposal permission required")
        institution, origin_id, circuits = await proposal_scope(
            session, organization_id, data
        )
        grant_id = await require_proposal_scope(
            session, user.id, organization_id, circuits
        )
        if isinstance(data, DirectorProposal):
            if data.candidate_user_id == user.id:
                raise HTTPException(403, "Self appointment forbidden")
            if await session.get(Profile, data.candidate_user_id) is None:
                raise HTTPException(404, "Candidate must sign in before appointment")
        proposal = TerritorialProposal(
            organization_id=organization_id,
            grant_id=grant_id,
            kind=data.kind,
            payload=data.model_dump(mode="json"),
            origin_assignment_id=origin_id,
            reason=data.reason,
        )
        session.add(proposal)
        await session.flush()
        repository.audit(
            session,
            user.id,
            "territory.proposal_submitted",
            organization_id=organization_id,
            institution_id=institution.id if institution else None,
            target_id=proposal.id,
            reason=data.reason,
        )
    return proposal


async def list_proposals(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
) -> Sequence[TerritorialProposal]:
    query = select(TerritorialProposal).where(
        TerritorialProposal.organization_id == organization_id
    )
    central = grants_query(user.id, "mep:review_proposals").where(
        TerritorialGrant.organization_id == organization_id,
        TerritorialGrant.profile == "mep_central",
    )
    if await session.scalar(central) is None:
        own = grants_query(user.id, "mep:propose").where(
            TerritorialGrant.organization_id == organization_id
        )
        if await session.scalar(own) is None:
            raise HTTPException(403, "Proposal list unavailable")
        query = query.where(
            TerritorialProposal.grant_id.in_(own),
            or_(
                TerritorialProposal.status != "pending",
                TerritorialProposal.origin_assignment_id.is_(None),
                select(InstitutionCircuitAssignment.id)
                .where(
                    InstitutionCircuitAssignment.id
                    == TerritorialProposal.origin_assignment_id,
                    effective_assignment(),
                )
                .correlate(TerritorialProposal)
                .exists(),
            ),
        )
    return (
        await session.scalars(
            query.order_by(
                TerritorialProposal.created_at.desc(),
                TerritorialProposal.id,
            ).limit(100)
        )
    ).all()


async def review_proposal(
    session: AsyncSession,
    user: CurrentUser,
    organization_id: uuid.UUID,
    proposal_id: uuid.UUID,
    review: ReviewIn,
) -> TerritorialProposal:
    async with session.begin():
        await require_central(session, user.id, organization_id, "mep:review_proposals")
        proposal = await session.scalar(
            select(TerritorialProposal)
            .where(
                TerritorialProposal.organization_id == organization_id,
                TerritorialProposal.id == proposal_id,
            )
            .with_for_update()
        )
        if proposal is None:
            raise HTTPException(404, "Proposal unavailable")
        if proposal.status != "pending":
            raise HTTPException(409, "Proposal already resolved")
        proposer_id = await session.scalar(
            select(OrganizationMembership.user_id)
            .join(
                TerritorialGrant,
                TerritorialGrant.membership_id == OrganizationMembership.id,
            )
            .where(TerritorialGrant.id == proposal.grant_id)
        )
        if proposer_id is None or proposer_id == user.id:
            raise HTTPException(403, "Independent reviewer required")
        data = proposal_input_adapter.validate_python(proposal.payload)
        if review.decision == "approve":
            institution, origin_id, circuits = await proposal_scope(
                session, organization_id, data
            )
            if origin_id != proposal.origin_assignment_id:
                raise HTTPException(
                    409, "Institutional assignment changed; request a new proposal"
                )
            await require_proposal_scope(
                session, proposer_id, organization_id, circuits, proposal.grant_id
            )
            if isinstance(data, RegisterProposal):
                result = await service.create_institution_in_transaction(
                    session,
                    user,
                    organization_id,
                    InstitutionIn.model_validate(data.institution.model_dump()),
                    proposal.id,
                )
            elif isinstance(data, AssignProposal) and institution is not None:
                await require_central(
                    session, user.id, organization_id, "mep:assign_circuit"
                )
                result = await move_circuit_in_transaction(
                    session, user.id, institution, data
                )
            else:
                assert isinstance(data, DirectorProposal)
                result = await service.request_director_in_transaction(
                    session,
                    user,
                    data.institution_id,
                    DirectorIn(
                        candidate_user_id=data.candidate_user_id, reason=data.reason
                    ),
                )
            proposal.result_id = result.id
        proposal.status = "approved" if review.decision == "approve" else "rejected"
        proposal.resolved_at = now_utc()
        proposal.resolved_by = user.id
        proposal.resolution_reason = review.reason
        repository.audit(
            session,
            user.id,
            f"territory.proposal_{proposal.status}",
            organization_id=organization_id,
            target_id=proposal.id,
            reason=review.reason,
        )
    return proposal
