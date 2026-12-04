import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.gradebook.models import GradeEntry, GradeItem, GradeScheme


async def scheme_for_offering(
    session: AsyncSession, institution: uuid.UUID, offering_id: uuid.UUID
) -> GradeScheme | None:
    return await session.scalar(
        select(GradeScheme).where(
            GradeScheme.institution_id == institution,
            GradeScheme.offering_id == offering_id,
        )
    )


async def item(
    session: AsyncSession,
    institution: uuid.UUID,
    item_id: uuid.UUID,
    *,
    lock: bool = False,
) -> GradeItem | None:
    query = select(GradeItem).where(
        GradeItem.id == item_id, GradeItem.institution_id == institution
    )
    return await session.scalar(query.with_for_update() if lock else query)


async def entry(
    session: AsyncSession,
    institution: uuid.UUID,
    entry_id: uuid.UUID,
    *,
    lock: bool = False,
) -> GradeEntry | None:
    query = select(GradeEntry).where(
        GradeEntry.id == entry_id, GradeEntry.institution_id == institution
    )
    return await session.scalar(query.with_for_update() if lock else query)
