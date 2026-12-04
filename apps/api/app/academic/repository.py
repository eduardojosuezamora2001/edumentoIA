import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic import models

RESOURCES = {
    "campuses": models.Campus,
    "programs": models.Program,
    "cycles": models.Cycle,
    "sections": models.Section,
    "section-groups": models.SectionGroup,
    "levels": models.Level,
    "subjects": models.Subject,
    "program-subjects": models.ProgramSubject,
    "periods": models.Period,
    "offerings": models.Offering,
    "groups": models.Group,
    "teaching-assignments": models.TeachingAssignment,
}


async def scoped(
    session: AsyncSession, model: type, institution_id: uuid.UUID, item_id: uuid.UUID
):
    return await session.scalar(
        select(model).where(model.id == item_id, model.institution_id == institution_id)
    )


async def listed(
    session: AsyncSession,
    model: type,
    institution_id: uuid.UUID,
    limit: int,
    offset: int,
    status: str | None = None,
    search: str | None = None,
    section_id: uuid.UUID | None = None,
):
    query = select(model).where(model.institution_id == institution_id)
    if section_id is not None and model is models.SectionGroup:
        query = query.where(models.SectionGroup.section_id == section_id)
    status_column = getattr(model, "status", None)
    if status and status_column is not None:
        query = query.where(status_column == status)
    if search:
        fields = [
            getattr(model, name).ilike(f"%{search}%")
            for name in ("code", "name")
            if hasattr(model, name)
        ]
        if fields:
            query = query.where(or_(*fields))
    return (
        await session.scalars(query.order_by(model.id).limit(limit).offset(offset))
    ).all()
