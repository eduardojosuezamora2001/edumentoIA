import uuid

from fastapi import APIRouter

from app.tenancy import territorial_directory, territorial_units
from app.tenancy import territorial_service as service
from app.tenancy.router import SessionDep, UserDep
from app.tenancy.territorial_schemas import (
    CircuitAssignmentOut,
    CircuitMoveIn,
    GrantIn,
    GrantOut,
    ProposalInput,
    ProposalOut,
    ReasonIn,
    RegionalDetailOut,
    RegionalDirectoryOut,
    ReviewIn,
    TerritoryUnitIn,
    TerritoryUnitOut,
)

router = APIRouter(
    prefix="/api/v1/organizations/{organization_id}", tags=["territorial-government"]
)


@router.get("/regional-directorates", response_model=RegionalDirectoryOut)
async def regional_directory(
    organization_id: uuid.UUID, session: SessionDep, user: UserDep
):
    return await territorial_directory.regional_directory(
        session, user.id, organization_id
    )


@router.post("/regional-directorates", response_model=TerritoryUnitOut, status_code=201)
async def create_regional_directorate(
    organization_id: uuid.UUID,
    data: TerritoryUnitIn,
    session: SessionDep,
    user: UserDep,
):
    return await territorial_units.create_region(
        session, user.id, organization_id, data
    )


@router.post(
    "/regional-directorates/{regional_directorate_id}/circuits",
    response_model=TerritoryUnitOut,
    status_code=201,
)
async def create_educational_circuit(
    organization_id: uuid.UUID,
    regional_directorate_id: uuid.UUID,
    data: TerritoryUnitIn,
    session: SessionDep,
    user: UserDep,
):
    return await territorial_units.create_circuit(
        session, user.id, organization_id, regional_directorate_id, data
    )


@router.get(
    "/regional-directorates/{regional_directorate_id}", response_model=RegionalDetailOut
)
async def regional_detail(
    organization_id: uuid.UUID,
    regional_directorate_id: uuid.UUID,
    session: SessionDep,
    user: UserDep,
):
    return await territorial_directory.regional_detail(
        session, user.id, organization_id, regional_directorate_id
    )


@router.get("/territorial-grants", response_model=list[GrantOut])
async def list_grants(organization_id: uuid.UUID, session: SessionDep, user: UserDep):
    return await service.list_grants(session, user, organization_id)


@router.post("/territorial-grants", response_model=GrantOut, status_code=201)
async def create_grant(
    organization_id: uuid.UUID, data: GrantIn, session: SessionDep, user: UserDep
):
    return await service.grant_territory(session, user, organization_id, data)


@router.post("/territorial-grants/{grant_id}/revoke", response_model=GrantOut)
async def revoke_grant(
    organization_id: uuid.UUID,
    grant_id: uuid.UUID,
    data: ReasonIn,
    session: SessionDep,
    user: UserDep,
):
    return await service.revoke_grant(
        session, user, organization_id, grant_id, data.reason
    )


@router.post(
    "/institutions/{institution_id}/circuit-assignment",
    response_model=CircuitAssignmentOut,
)
async def assign_circuit(
    organization_id: uuid.UUID,
    institution_id: uuid.UUID,
    data: CircuitMoveIn,
    session: SessionDep,
    user: UserDep,
):
    return await service.assign_circuit(
        session, user, organization_id, institution_id, data
    )


@router.get("/territorial-proposals", response_model=list[ProposalOut])
async def list_proposals(
    organization_id: uuid.UUID, session: SessionDep, user: UserDep
):
    return await service.list_proposals(session, user, organization_id)


@router.post("/territorial-proposals", response_model=ProposalOut, status_code=201)
async def submit_proposal(
    organization_id: uuid.UUID,
    data: ProposalInput,
    session: SessionDep,
    user: UserDep,
):
    return await service.submit_proposal(session, user, organization_id, data)


@router.post("/territorial-proposals/{proposal_id}/review", response_model=ProposalOut)
async def review_proposal(
    organization_id: uuid.UUID,
    proposal_id: uuid.UUID,
    data: ReviewIn,
    session: SessionDep,
    user: UserDep,
):
    return await service.review_proposal(
        session, user, organization_id, proposal_id, data
    )
