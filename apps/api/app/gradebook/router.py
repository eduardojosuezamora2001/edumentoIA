import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.service import require_manager
from app.attendance.service import staff_group_access
from app.core.database import get_session
from app.gradebook import models, repository, schemas, service
from app.identity_access.auth import CurrentUser, current_user

router = APIRouter(prefix="/api/v1/institutions/{institution_id}", tags=["gradebook"])
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]


@router.post("/grade-schemes", response_model=schemas.SchemeOut, status_code=201)
async def create_scheme(
    institution_id: uuid.UUID, data: schemas.SchemeIn, session: Session, user: User
):
    return await service.create_scheme(session, user.id, institution_id, data)


@router.get(
    "/grade-schemes/by-offering/{offering_id}", response_model=schemas.SchemeOut
)
async def read_scheme(
    institution_id: uuid.UUID, offering_id: uuid.UUID, session: Session, user: User
):
    await require_manager(session, user.id, institution_id)
    item = await repository.scheme_for_offering(session, institution_id, offering_id)
    if item is None:
        raise HTTPException(404, "Grade scheme unavailable")
    return item


@router.post(
    "/grade-schemes/{scheme_id}/categories",
    response_model=schemas.CategoryOut,
    status_code=201,
)
async def add_category(
    institution_id: uuid.UUID,
    scheme_id: uuid.UUID,
    data: schemas.CategoryIn,
    session: Session,
    user: User,
):
    return await service.add_category(session, user.id, institution_id, scheme_id, data)


@router.get(
    "/grade-schemes/{scheme_id}/categories", response_model=list[schemas.CategoryOut]
)
async def list_categories(
    institution_id: uuid.UUID, scheme_id: uuid.UUID, session: Session, user: User
):
    await require_manager(session, user.id, institution_id)
    scheme = await session.scalar(
        select(models.GradeScheme.id).where(
            models.GradeScheme.id == scheme_id,
            models.GradeScheme.institution_id == institution_id,
        )
    )
    if scheme is None:
        raise HTTPException(404, "Grade scheme unavailable")
    return (
        await session.scalars(
            select(models.GradeCategory)
            .where(models.GradeCategory.scheme_id == scheme_id)
            .order_by(models.GradeCategory.name)
        )
    ).all()


@router.post("/grade-schemes/{scheme_id}/activate", response_model=schemas.SchemeOut)
async def activate_scheme(
    institution_id: uuid.UUID, scheme_id: uuid.UUID, session: Session, user: User
):
    return await service.activate_scheme(session, user.id, institution_id, scheme_id)


@router.post(
    "/groups/{group_id}/grade-items", response_model=schemas.ItemOut, status_code=201
)
async def create_item(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    data: schemas.ItemIn,
    session: Session,
    user: User,
):
    return await service.create_item(session, user.id, institution_id, group_id, data)


@router.get(
    "/groups/{group_id}/gradebook-config", response_model=schemas.GradebookConfigOut
)
async def group_config(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    group = await staff_group_access(session, user.id, institution_id, group_id)
    scheme = await repository.scheme_for_offering(
        session, institution_id, group.offering_id
    )
    categories = []
    if scheme:
        categories = (
            await session.scalars(
                select(models.GradeCategory)
                .where(models.GradeCategory.scheme_id == scheme.id)
                .order_by(models.GradeCategory.name)
            )
        ).all()
    return schemas.GradebookConfigOut.model_validate(
        {"scheme": scheme, "categories": categories}
    )


@router.get("/groups/{group_id}/grade-items", response_model=list[schemas.ItemOut])
async def list_items(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    await staff_group_access(session, user.id, institution_id, group_id)
    return (
        await session.scalars(
            select(models.GradeItem)
            .where(
                models.GradeItem.group_id == group_id,
                models.GradeItem.institution_id == institution_id,
            )
            .order_by(models.GradeItem.created_at)
        )
    ).all()


@router.post(
    "/grade-items/{item_id}/grades", response_model=schemas.GradeOut, status_code=201
)
async def record_grade(
    institution_id: uuid.UUID,
    item_id: uuid.UUID,
    data: schemas.GradeIn,
    session: Session,
    user: User,
):
    return await service.record_grade(session, user.id, institution_id, item_id, data)


@router.get("/groups/{group_id}/grades", response_model=list[schemas.GradeOut])
async def list_grades(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    session: Session,
    user: User,
    item_id: uuid.UUID | None = None,
):
    await staff_group_access(session, user.id, institution_id, group_id)
    query = select(models.GradeEntry).where(
        models.GradeEntry.group_id == group_id,
        models.GradeEntry.institution_id == institution_id,
    )
    if item_id is not None:
        query = query.where(models.GradeEntry.item_id == item_id)
    return (await session.scalars(query.order_by(models.GradeEntry.recorded_at))).all()


@router.post("/grades/{entry_id}/publish", response_model=schemas.GradeOut)
async def publish_grade(
    institution_id: uuid.UUID, entry_id: uuid.UUID, session: Session, user: User
):
    return await service.publish_grade(session, user.id, institution_id, entry_id)


@router.get(
    "/grades/{entry_id}/revisions", response_model=list[schemas.GradeRevisionOut]
)
async def list_revisions(
    institution_id: uuid.UUID, entry_id: uuid.UUID, session: Session, user: User
):
    entry = await repository.entry(session, institution_id, entry_id)
    if entry is None:
        raise HTTPException(404, "Grade unavailable")
    await staff_group_access(session, user.id, institution_id, entry.group_id)
    return (
        await session.scalars(
            select(models.GradeRevision)
            .where(
                models.GradeRevision.entry_id == entry_id,
                models.GradeRevision.institution_id == institution_id,
            )
            .order_by(models.GradeRevision.changed_at)
        )
    ).all()


@router.get(
    "/groups/{group_id}/enrollments/{enrollment_id}/grade-result",
    response_model=schemas.GradeResultOut,
)
async def grade_result(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    enrollment_id: uuid.UUID,
    session: Session,
    user: User,
):
    return await service.group_result(
        session, user.id, institution_id, group_id, enrollment_id
    )


@router.get("/my/enrollments/{enrollment_id}/final-grade", response_model=schemas.GradeResultOut)
async def own_final_grade(
    institution_id: uuid.UUID, enrollment_id: uuid.UUID, session: Session, user: User
):
    return await service.own_final_grade(session, user.id, institution_id, enrollment_id)


@router.post("/groups/{group_id}/close-gradebook", response_model=schemas.ClosureOut)
async def close_group(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    return await service.close_group(session, user.id, institution_id, group_id)


@router.post("/periods/{period_id}/close", response_model=schemas.PeriodClosureOut)
async def close_period(
    institution_id: uuid.UUID, period_id: uuid.UUID, session: Session, user: User
):
    return await service.close_period(session, user.id, institution_id, period_id)


@router.post("/school-years/{year}/close", status_code=204)
async def close_school_year(
    institution_id: uuid.UUID,
    year: Annotated[int, Path(ge=1, le=9998)],
    session: Session,
    user: User,
) -> Response:
    await service.close_school_year(session, user.id, institution_id, year)
    return Response(status_code=204)


@router.post(
    "/grades/{entry_id}/rectifications",
    response_model=schemas.RectificationOut,
    status_code=201,
)
async def request_rectification(
    institution_id: uuid.UUID,
    entry_id: uuid.UUID,
    data: schemas.RectificationIn,
    session: Session,
    user: User,
):
    return await service.request_rectification(
        session, user.id, institution_id, entry_id, data
    )


@router.get(
    "/grades/{entry_id}/rectifications", response_model=list[schemas.RectificationOut]
)
async def list_rectifications(
    institution_id: uuid.UUID, entry_id: uuid.UUID, session: Session, user: User
):
    entry = await repository.entry(session, institution_id, entry_id)
    if entry is None:
        raise HTTPException(404, "Grade unavailable")
    await staff_group_access(session, user.id, institution_id, entry.group_id)
    return (
        await session.scalars(
            select(models.GradeRectification)
            .where(
                models.GradeRectification.entry_id == entry_id,
                models.GradeRectification.institution_id == institution_id,
            )
            .order_by(models.GradeRectification.requested_at)
        )
    ).all()


@router.post(
    "/grade-rectifications/{request_id}/approve",
    response_model=schemas.RectificationOut,
)
async def approve_rectification(
    institution_id: uuid.UUID, request_id: uuid.UUID, session: Session, user: User
):
    return await service.decide_rectification(
        session, user.id, institution_id, request_id, True
    )


@router.post(
    "/grade-rectifications/{request_id}/reject", response_model=schemas.RectificationOut
)
async def reject_rectification(
    institution_id: uuid.UUID, request_id: uuid.UUID, session: Session, user: User
):
    return await service.decide_rectification(
        session, user.id, institution_id, request_id, False
    )


@router.post(
    "/grade-rectifications/{request_id}/execute",
    response_model=schemas.RectificationOut,
)
async def execute_rectification(
    institution_id: uuid.UUID, request_id: uuid.UUID, session: Session, user: User
):
    return await service.execute_rectification(
        session, user.id, institution_id, request_id
    )
