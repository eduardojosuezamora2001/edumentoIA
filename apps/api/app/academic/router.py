import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic import repository, schemas, service
from app.core.database import get_session
from app.identity_access.auth import CurrentUser, current_user

router = APIRouter(prefix="/api/v1", tags=["academic"])
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]
Resource = Literal[
    "campuses",
    "programs",
    "cycles",
    "sections",
    "section-groups",
    "levels",
    "subjects",
    "program-subjects",
    "periods",
    "offerings",
    "groups",
    "teaching-assignments",
]

OUTPUTS = {
    "campuses": schemas.CampusOut,
    "programs": schemas.ProgramOut,
    "cycles": schemas.CycleOut,
    "sections": schemas.SectionOut,
    "section-groups": schemas.SectionGroupOut,
    "levels": schemas.LevelOut,
    "subjects": schemas.SubjectOut,
    "program-subjects": schemas.ProgramSubjectOut,
    "periods": schemas.PeriodOut,
    "offerings": schemas.OfferingOut,
    "groups": schemas.GroupOut,
    "teaching-assignments": schemas.AssignmentOut,
}


@router.get(
    "/institutions/{institution_id}/academic/capabilities",
    response_model=schemas.CapabilitiesOut,
)
async def get_capabilities(institution_id: uuid.UUID, session: Session, user: User):
    return await service.capabilities(session, user.id, institution_id)


def validate(resource: Resource, body: dict) -> dict:
    try:
        model = service.INPUTS[resource].model_validate(body)
        data = model.model_dump()
        if resource in ("programs", "levels"):
            for field in ("organization_mode", "allow_direct_enrollment", "cycle_id"):
                if field not in model.model_fields_set:
                    data.pop(field, None)
        return data
    except ValidationError as exc:
        raise RequestValidationError(exc.errors(include_context=False)) from exc


def output(resource: Resource, item):
    return OUTPUTS[resource].model_validate(item)


@router.get("/institutions/{institution_id}/academic/{resource}")
async def list_resources(
    institution_id: uuid.UUID,
    resource: Resource,
    session: Session,
    user: User,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
    status: str | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    section_id: uuid.UUID | None = None,
):
    await service.require_manager(session, user.id, institution_id)
    if section_id is not None and resource != "section-groups":
        raise HTTPException(422, "Section filtering applies to section-group links")
    rows = await repository.listed(
        session,
        repository.RESOURCES[resource],
        institution_id,
        limit,
        offset,
        status,
        search,
        section_id,
    )
    return [output(resource, row) for row in rows]


@router.get("/institutions/{institution_id}/academic/{resource}/{item_id}")
async def get_resource(
    institution_id: uuid.UUID,
    resource: Resource,
    item_id: uuid.UUID,
    session: Session,
    user: User,
):
    await service.require_manager(session, user.id, institution_id)
    item = await repository.scoped(
        session, repository.RESOURCES[resource], institution_id, item_id
    )
    if item is None:
        raise HTTPException(404, "Resource unavailable")
    return output(resource, item)


@router.post("/institutions/{institution_id}/academic/{resource}", status_code=201)
async def create_resource(
    institution_id: uuid.UUID,
    resource: Resource,
    body: dict,
    session: Session,
    user: User,
):
    item = await service.create(
        session, user.id, institution_id, resource, validate(resource, body)
    )
    return output(resource, item)


@router.put("/institutions/{institution_id}/academic/{resource}/{item_id}")
async def update_resource(
    institution_id: uuid.UUID,
    resource: Resource,
    item_id: uuid.UUID,
    body: dict,
    session: Session,
    user: User,
):
    if resource in ("program-subjects", "teaching-assignments"):
        raise HTTPException(405, "Use dedicated lifecycle operation")
    item = await service.update(
        session, user.id, institution_id, resource, item_id, validate(resource, body)
    )
    return output(resource, item)


@router.delete(
    "/institutions/{institution_id}/academic/{resource}/{item_id}", status_code=204
)
async def delete_resource(
    institution_id: uuid.UUID,
    resource: Resource,
    item_id: uuid.UUID,
    session: Session,
    user: User,
):
    await service.delete(session, user.id, institution_id, resource, item_id)


@router.post(
    "/institutions/{institution_id}/academic/teaching-assignments/{assignment_id}/end",
    response_model=schemas.AssignmentOut,
)
async def end_assignment(
    institution_id: uuid.UUID, assignment_id: uuid.UUID, session: Session, user: User
):
    return await service.end_assignment(session, user.id, institution_id, assignment_id)


@router.get(
    "/institutions/{institution_id}/my-groups", response_model=list[schemas.GroupOut]
)
async def my_groups(institution_id: uuid.UUID, session: Session, user: User):
    return await service.own_groups(session, user.id, institution_id)
