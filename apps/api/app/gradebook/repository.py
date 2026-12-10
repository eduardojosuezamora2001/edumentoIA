import uuid
from collections.abc import Collection
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.gradebook.models import GradeEntry, GradeItem, GradeScheme
from app.students.models import Enrollment, StudentInstitutionRecord


async def published_activity_scores(
    session: AsyncSession,
    institution: uuid.UUID,
    group: uuid.UUID,
    actor: uuid.UUID,
    activity_ids: Collection[uuid.UUID],
) -> dict[uuid.UUID, tuple[Decimal, Decimal]]:
    rows = await session.execute(
        select(GradeItem.activity_id, GradeEntry.points, GradeItem.max_points)
        .join(GradeItem, GradeItem.id == GradeEntry.item_id)
        .join(Enrollment, Enrollment.id == GradeEntry.enrollment_id)
        .join(
            StudentInstitutionRecord,
            StudentInstitutionRecord.id == Enrollment.record_id,
        )
        .where(
            GradeEntry.institution_id == institution,
            GradeEntry.group_id == group,
            GradeEntry.status == "published",
            GradeItem.activity_id.in_(activity_ids),
            Enrollment.status == "active",
            StudentInstitutionRecord.institution_id == institution,
            StudentInstitutionRecord.linked_user_id == actor,
        )
    )
    return {activity: (points, maximum) for activity, points, maximum in rows}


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
