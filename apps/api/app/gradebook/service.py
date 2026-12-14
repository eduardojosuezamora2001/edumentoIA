import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import Group, Offering, Period, TeachingAssignment
from app.academic.service import (
    is_current_director,
    lock_configuration,
    require_manager,
)
from app.attendance.service import staff_group_access
from app.classroom.models import Activity, Attempt
from app.gradebook import models, repository, schemas
from app.identity_access.models import now_utc
from app.students.models import Enrollment, StudentInstitutionRecord
from app.tenancy.repository import audit


def snapshot(entry: models.GradeEntry) -> dict:
    return {
        "points": str(entry.points),
        "status": entry.status,
        "source": entry.source,
        "source_attempt_id": str(entry.source_attempt_id)
        if entry.source_attempt_id
        else None,
        "comment": entry.comment,
    }


def revise(
    session: AsyncSession,
    entry: models.GradeEntry,
    actor: uuid.UUID,
    reason: str,
    before: dict,
) -> None:
    session.add(
        models.GradeRevision(
            institution_id=entry.institution_id,
            entry_id=entry.id,
            old_points=Decimal(before["points"]),
            new_points=entry.points,
            old_status=before["status"],
            new_status=entry.status,
            reason=reason,
            old_payload=before,
            new_payload=snapshot(entry),
            changed_by=actor,
        )
    )


async def create_scheme(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    data: schemas.SchemeIn,
) -> models.GradeScheme:
    async with session.begin():
        await require_manager(session, actor, institution)
        offering = await session.scalar(
            select(Offering)
            .where(
                Offering.id == data.offering_id, Offering.institution_id == institution
            )
            .with_for_update()
        )
        if offering is None or offering.status == "closed":
            raise HTTPException(404, "Offering unavailable")
        if await repository.scheme_for_offering(session, institution, data.offering_id):
            raise HTTPException(409, "Grade scheme already exists")
        item = models.GradeScheme(
            institution_id=institution,
            offering_id=data.offering_id,
            name=data.name,
            created_by=actor,
        )
        session.add(item)
        await session.flush()
        audit(
            session,
            actor,
            "gradebook.scheme_created",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def add_category(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    scheme_id: uuid.UUID,
    data: schemas.CategoryIn,
) -> models.GradeCategory:
    async with session.begin():
        await require_manager(session, actor, institution)
        scheme = await session.scalar(
            select(models.GradeScheme)
            .where(
                models.GradeScheme.id == scheme_id,
                models.GradeScheme.institution_id == institution,
            )
            .with_for_update()
        )
        if scheme is None:
            raise HTTPException(404, "Grade scheme unavailable")
        if scheme.status != "draft":
            raise HTTPException(409, "Activated scheme is immutable")
        names = (
            await session.scalars(
                select(models.GradeCategory.name).where(
                    models.GradeCategory.scheme_id == scheme_id
                )
            )
        ).all()
        if data.name in names:
            raise HTTPException(409, "Category already exists")
        item = models.GradeCategory(
            institution_id=institution,
            scheme_id=scheme_id,
            name=data.name,
            weight=data.weight,
        )
        session.add(item)
        await session.flush()
        audit(
            session,
            actor,
            "gradebook.category_created",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def activate_scheme(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    scheme_id: uuid.UUID,
) -> models.GradeScheme:
    async with session.begin():
        await require_manager(session, actor, institution)
        item = await session.scalar(
            select(models.GradeScheme)
            .where(
                models.GradeScheme.id == scheme_id,
                models.GradeScheme.institution_id == institution,
            )
            .with_for_update()
        )
        if item is None:
            raise HTTPException(404, "Grade scheme unavailable")
        if item.status != "draft":
            raise HTTPException(409, "Grade scheme already active")
        categories = (
            await session.scalars(
                select(models.GradeCategory).where(
                    models.GradeCategory.scheme_id == scheme_id
                )
            )
        ).all()
        if not categories or sum(
            (category.weight for category in categories), Decimal(0)
        ) != Decimal(100):
            raise HTTPException(422, "Category weights must total 100")
        item.status = "active"
        audit(
            session,
            actor,
            "gradebook.scheme_activated",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def create_item(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
    data: schemas.ItemIn,
) -> models.GradeItem:
    async with session.begin():
        group = await staff_group_access(
            session, actor, institution, group_id, write=True
        )
        category = await session.scalar(
            select(models.GradeCategory).where(
                models.GradeCategory.id == data.category_id,
                models.GradeCategory.institution_id == institution,
            )
        )
        scheme = (
            await session.get(models.GradeScheme, category.scheme_id)
            if category
            else None
        )
        activity = await session.scalar(
            select(Activity).where(
                Activity.id == data.activity_id,
                Activity.institution_id == institution,
            )
        )
        if (
            category is None
            or scheme is None
            or scheme.offering_id != group.offering_id
            or scheme.status != "active"
            or activity is None
            or activity.group_id != group_id
            or activity.status not in ("published", "closed")
        ):
            raise HTTPException(
                422, "Category or published activity unavailable for group"
            )
        try:
            max_points = Decimal(str(activity.content["points"]))
        except (KeyError, InvalidOperation, TypeError) as exc:
            raise HTTPException(422, "Activity points unavailable") from exc
        if max_points <= 0 or max_points.quantize(Decimal("0.01")) != max_points:
            raise HTTPException(
                422, "Activity points must be positive with two decimals"
            )
        if await session.scalar(
            select(models.GradeItem.id).where(
                models.GradeItem.activity_id == activity.id
            )
        ):
            raise HTTPException(409, "Activity already in gradebook")
        item = models.GradeItem(
            institution_id=institution,
            group_id=group_id,
            activity_id=activity.id,
            category_id=category.id,
            max_points=max_points,
            created_by=actor,
        )
        session.add(item)
        await session.flush()
        audit(
            session,
            actor,
            "gradebook.item_created",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def points_from_attempt(
    session: AsyncSession,
    institution: uuid.UUID,
    item: models.GradeItem,
    enrollment: Enrollment,
    attempt_id: uuid.UUID,
) -> Decimal:
    attempt = await session.scalar(
        select(Attempt).where(
            Attempt.id == attempt_id,
            Attempt.institution_id == institution,
            Attempt.activity_id == item.activity_id,
        )
    )
    record = await session.get(StudentInstitutionRecord, enrollment.record_id)
    if (
        attempt is None
        or attempt.status not in ("graded", "released")
        or record is None
        or record.linked_user_id is None
        or attempt.student_id != record.linked_user_id
        or not attempt.grades
    ):
        raise HTTPException(422, "Reviewed attempt for enrolled student required")
    try:
        values = [Decimal(str(value["points"])) for value in attempt.grades.values()]
    except (KeyError, TypeError, InvalidOperation) as exc:
        raise HTTPException(422, "Attempt has unreviewed answers") from exc
    if not values:
        raise HTTPException(422, "Attempt has no grades")
    return sum(values, Decimal(0))


async def record_grade(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    item_id: uuid.UUID,
    data: schemas.GradeIn,
) -> models.GradeEntry:
    async with session.begin():
        item = await repository.item(session, institution, item_id, lock=True)
        if item is None:
            raise HTTPException(404, "Grade item unavailable")
        await staff_group_access(session, actor, institution, item.group_id, write=True)
        enrollment = await session.scalar(
            select(Enrollment).where(
                Enrollment.id == data.enrollment_id,
                Enrollment.institution_id == institution,
                Enrollment.group_id == item.group_id,
                Enrollment.status == "active",
            )
        )
        if enrollment is None:
            raise HTTPException(422, "Active enrollment required")
        if data.points is not None:
            points = data.points
        elif data.attempt_id is not None:
            points = await points_from_attempt(
                session, institution, item, enrollment, data.attempt_id
            )
        else:
            raise HTTPException(422, "Grade source required")
        if points.quantize(Decimal("0.01")) != points:
            raise HTTPException(422, "Points require at most two decimals")
        if points < 0 or points > item.max_points:
            raise HTTPException(422, "Points outside activity maximum")
        existing = await session.scalar(
            select(models.GradeEntry)
            .where(
                models.GradeEntry.item_id == item.id,
                models.GradeEntry.enrollment_id == enrollment.id,
            )
            .with_for_update()
        )
        source = "assessment" if data.attempt_id else "manual"
        if existing:
            if not data.reason:
                raise HTTPException(422, "A reason is required to change a grade")
            before = snapshot(existing)
            if (
                existing.points == points
                and existing.source == source
                and existing.source_attempt_id == data.attempt_id
                and existing.comment == data.comment
            ):
                raise HTTPException(409, "No change to grade")
            existing.points = points
            existing.source = source
            existing.source_attempt_id = data.attempt_id
            existing.comment = data.comment
            revise(session, existing, actor, data.reason, before)
            result = existing
        else:
            result = models.GradeEntry(
                institution_id=institution,
                group_id=item.group_id,
                item_id=item.id,
                enrollment_id=enrollment.id,
                points=points,
                source=source,
                source_attempt_id=data.attempt_id,
                comment=data.comment,
                recorded_by=actor,
            )
            session.add(result)
            await session.flush()
        audit(
            session,
            actor,
            "gradebook.grade_recorded",
            institution_id=institution,
            target_id=result.id,
        )
    return result


async def publish_grade(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    entry_id: uuid.UUID,
) -> models.GradeEntry:
    async with session.begin():
        item = await repository.entry(session, institution, entry_id, lock=True)
        if item is None:
            raise HTTPException(404, "Grade unavailable")
        await staff_group_access(session, actor, institution, item.group_id, write=True)
        if item.status != "draft":
            raise HTTPException(409, "Grade already published")
        before = snapshot(item)
        item.status = "published"
        revise(session, item, actor, "Published by authorized staff", before)
        audit(
            session,
            actor,
            "gradebook.grade_published",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def group_result(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
    enrollment_id: uuid.UUID,
) -> schemas.GradeResultOut:
    group = await staff_group_access(session, actor, institution, group_id)
    enrollment = await session.scalar(
        select(Enrollment).where(
            Enrollment.id == enrollment_id,
            Enrollment.institution_id == institution,
            Enrollment.group_id == group_id,
        )
    )
    if enrollment is None:
        raise HTTPException(404, "Enrollment unavailable")
    return await published_group_result(session, group, enrollment)


async def published_group_result(
    session: AsyncSession, group: Group, enrollment: Enrollment
) -> schemas.GradeResultOut:
    institution, group_id, enrollment_id = group.institution_id, group.id, enrollment.id
    scheme = await repository.scheme_for_offering(
        session, institution, group.offering_id
    )
    if scheme is None or scheme.status != "active":
        raise HTTPException(409, "Active grade scheme required")
    categories = (
        await session.scalars(
            select(models.GradeCategory).where(
                models.GradeCategory.scheme_id == scheme.id
            )
        )
    ).all()
    items = (
        await session.scalars(
            select(models.GradeItem).where(models.GradeItem.group_id == group_id)
        )
    ).all()
    grades = (
        await session.scalars(
            select(models.GradeEntry).where(
                models.GradeEntry.enrollment_id == enrollment_id,
                models.GradeEntry.institution_id == institution,
                models.GradeEntry.status == "published",
            )
        )
    ).all()
    by_item = {grade.item_id: grade for grade in grades}
    complete = bool(items) and all(item.id in by_item for item in items)
    complete = complete and all(
        any(item.category_id == category.id for item in items)
        for category in categories
    )
    result: Decimal | None = None
    if complete and categories:
        total = Decimal(0)
        for category in categories:
            relevant = [item for item in items if item.category_id == category.id]
            average = sum(
                (by_item[item.id].points / item.max_points for item in relevant),
                Decimal(0),
            ) / Decimal(len(relevant))
            total += average * category.weight
        result = total.quantize(Decimal("0.01"))
    closed = (
        await session.scalar(
            select(models.GroupClosure.id).where(
                models.GroupClosure.group_id == group_id
            )
        )
        is not None
    )
    return schemas.GradeResultOut(
        enrollment_id=enrollment_id,
        result_percent=result,
        complete=complete,
        closed=closed,
    )


async def own_final_grade(
    session: AsyncSession, actor: uuid.UUID, institution: uuid.UUID, enrollment_id: uuid.UUID
) -> schemas.GradeResultOut:
    from app.students.service import own_student_record

    anchor = await own_student_record(session, actor, institution)
    row = (
        await session.execute(
            select(Enrollment, Group)
            .join(Group, Group.id == Enrollment.group_id)
            .join(StudentInstitutionRecord, StudentInstitutionRecord.id == Enrollment.record_id)
            .where(
                Enrollment.id == enrollment_id,
                Enrollment.institution_id == Group.institution_id,
                Enrollment.institution_id == StudentInstitutionRecord.institution_id,
                StudentInstitutionRecord.student_id == anchor.student_id,
                StudentInstitutionRecord.linked_user_id == actor,
            )
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(404, "Enrollment unavailable")
    enrollment, group = row
    if group.status != "closed":
        return schemas.GradeResultOut(
            enrollment_id=enrollment.id, result_percent=None, complete=False, closed=False,
        )
    result = await published_group_result(session, group, enrollment)
    if not result.closed:
        result.result_percent = None
    return result


async def close_group(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
) -> models.GroupClosure:
    async with session.begin():
        await require_manager(session, actor, institution)
        group = await session.scalar(
            select(Group)
            .where(Group.id == group_id, Group.institution_id == institution)
            .with_for_update()
        )
        if group is None:
            raise HTTPException(404, "Group unavailable")
        if group.status != "active":
            raise HTTPException(409, "Active group required")
        scheme = await repository.scheme_for_offering(
            session, institution, group.offering_id
        )
        if scheme is None or scheme.status != "active":
            raise HTTPException(409, "Active grade scheme required")
        categories = (
            await session.scalars(
                select(models.GradeCategory.id).where(
                    models.GradeCategory.scheme_id == scheme.id
                )
            )
        ).all()
        items = (
            await session.scalars(
                select(models.GradeItem).where(models.GradeItem.group_id == group_id)
            )
        ).all()
        if not categories or any(
            not any(item.category_id == category for item in items)
            for category in categories
        ):
            raise HTTPException(409, "Every grade category needs an activity")
        enrollment_ids = (
            await session.scalars(
                select(Enrollment.id).where(
                    Enrollment.group_id == group_id,
                    Enrollment.institution_id == institution,
                    Enrollment.status == "active",
                )
            )
        ).all()
        published = (
            await session.execute(
                select(
                    models.GradeEntry.item_id, models.GradeEntry.enrollment_id
                ).where(
                    models.GradeEntry.group_id == group_id,
                    models.GradeEntry.institution_id == institution,
                    models.GradeEntry.status == "published",
                )
            )
        ).all()
        present = set(published)
        if any(
            (item.id, enrollment_id) not in present
            for item in items
            for enrollment_id in enrollment_ids
        ):
            raise HTTPException(
                409, "Publish every active student's grade before closing"
            )
        closure = models.GroupClosure(
            institution_id=institution, group_id=group_id, closed_by=actor
        )
        session.add(closure)
        group.status = "closed"
        await session.flush()
        audit(
            session,
            actor,
            "gradebook.group_closed",
            institution_id=institution,
            target_id=group_id,
        )
    return closure


async def close_period(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    period_id: uuid.UUID,
) -> schemas.PeriodClosureOut:
    async with session.begin():
        await require_closing_director(session, actor, institution)
        period = await session.scalar(
            select(Period)
            .where(Period.id == period_id, Period.institution_id == institution)
            .with_for_update()
        )
        if period is None:
            raise HTTPException(404, "Period unavailable")
        if period.status != "active":
            raise HTTPException(409, "Active period required")
        await close_period_classrooms(session, institution, [period_id])
        period.status = "closed"
        audit(
            session,
            actor,
            "gradebook.period_closed",
            institution_id=institution,
            target_id=period_id,
        )
    return schemas.PeriodClosureOut(period_id=period_id, status="closed")


async def require_closing_director(
    session: AsyncSession, actor: uuid.UUID, institution: uuid.UUID
) -> None:
    await require_manager(session, actor, institution)
    await lock_configuration(session, institution)
    if not await is_current_director(session, actor, institution):
        raise HTTPException(403, "Only the current director may close the school year")


async def close_period_classrooms(
    session: AsyncSession, institution: uuid.UUID, period_ids: list[uuid.UUID]
) -> None:
    offerings = (
        await session.scalars(
            select(Offering).where(
                Offering.period_id.in_(period_ids),
                Offering.institution_id == institution,
            )
        )
    ).all()
    groups = (
        await session.scalars(
            select(Group).where(
                Group.offering_id.in_([offering.id for offering in offerings]),
                Group.institution_id == institution,
            )
        )
    ).all()
    if not groups or any(group.status != "closed" for group in groups):
        raise HTTPException(409, "Every group must be closed first")
    await session.execute(
        update(TeachingAssignment)
        .where(
            TeachingAssignment.institution_id == institution,
            TeachingAssignment.group_id.in_([group.id for group in groups]),
            TeachingAssignment.status == "active",
        )
        .values(status="ended")
    )
    for offering in offerings:
        offering.status = "closed"


async def close_school_year(
    session: AsyncSession, actor: uuid.UUID, institution: uuid.UUID, year: int
) -> None:
    async with session.begin():
        await require_closing_director(session, actor, institution)
        periods = (
            await session.scalars(
                select(Period)
                .where(
                    Period.institution_id == institution,
                    Period.starts_on >= date(year, 1, 1),
                    Period.starts_on < date(year + 1, 1, 1),
                    Period.status != "closed",
                )
                .with_for_update()
            )
        ).all()
        if not periods or any(period.status != "active" for period in periods):
            raise HTTPException(
                409, "An active school year without planned periods is required"
            )
        await close_period_classrooms(
            session, institution, [period.id for period in periods]
        )
        for period in periods:
            period.status = "closed"
            audit(
                session,
                actor,
                "gradebook.period_closed",
                institution_id=institution,
                target_id=period.id,
                reason=str(year),
            )


async def request_rectification(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    entry_id: uuid.UUID,
    data: schemas.RectificationIn,
) -> models.GradeRectification:
    async with session.begin():
        entry = await repository.entry(session, institution, entry_id, lock=True)
        if entry is None:
            raise HTTPException(404, "Grade unavailable")
        await staff_group_access(session, actor, institution, entry.group_id)
        closure = await session.scalar(
            select(models.GroupClosure.id).where(
                models.GroupClosure.group_id == entry.group_id
            )
        )
        item = await repository.item(session, institution, entry.item_id)
        if closure is None or item is None or entry.status != "published":
            raise HTTPException(409, "Published grade in closed group required")
        if (
            data.proposed_points > item.max_points
            or data.proposed_points == entry.points
        ):
            raise HTTPException(422, "Proposed points invalid")
        pending = await session.scalar(
            select(models.GradeRectification.id).where(
                models.GradeRectification.entry_id == entry_id,
                models.GradeRectification.status.in_(("requested", "approved")),
            )
        )
        if pending:
            raise HTTPException(409, "Rectification already pending")
        request = models.GradeRectification(
            institution_id=institution,
            entry_id=entry_id,
            proposed_points=data.proposed_points,
            reason=data.reason,
            requested_by=actor,
        )
        session.add(request)
        await session.flush()
        audit(
            session,
            actor,
            "gradebook.rectification_requested",
            institution_id=institution,
            target_id=request.id,
        )
    return request


async def decide_rectification(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    request_id: uuid.UUID,
    approve: bool,
) -> models.GradeRectification:
    async with session.begin():
        await require_manager(session, actor, institution)
        request = await session.scalar(
            select(models.GradeRectification)
            .where(
                models.GradeRectification.id == request_id,
                models.GradeRectification.institution_id == institution,
            )
            .with_for_update()
        )
        if request is None:
            raise HTTPException(404, "Rectification unavailable")
        if request.status != "requested":
            raise HTTPException(409, "Rectification already reviewed")
        if request.requested_by == actor:
            raise HTTPException(403, "Independent reviewer required")
        request.status = "approved" if approve else "rejected"
        request.reviewed_by = actor
        request.reviewed_at = now_utc()
        audit(
            session,
            actor,
            "gradebook.rectification_reviewed",
            institution_id=institution,
            target_id=request.id,
        )
    return request


async def execute_rectification(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    request_id: uuid.UUID,
) -> models.GradeRectification:
    async with session.begin():
        await require_manager(session, actor, institution)
        request = await session.scalar(
            select(models.GradeRectification)
            .where(
                models.GradeRectification.id == request_id,
                models.GradeRectification.institution_id == institution,
            )
            .with_for_update()
        )
        if request is None:
            raise HTTPException(404, "Rectification unavailable")
        if request.status != "approved" or request.requested_by == actor:
            raise HTTPException(403, "Approved independent rectification required")
        entry = await repository.entry(
            session, institution, request.entry_id, lock=True
        )
        if entry is None or entry.status != "published":
            raise HTTPException(409, "Published grade unavailable")
        item = await repository.item(session, institution, entry.item_id)
        if item is None or request.proposed_points > item.max_points:
            raise HTTPException(422, "Proposed points exceed activity maximum")
        before = snapshot(entry)
        entry.points = request.proposed_points
        revise(session, entry, actor, request.reason, before)
        request.status = "executed"
        request.executed_by = actor
        request.executed_at = now_utc()
        audit(
            session,
            actor,
            "gradebook.rectification_executed",
            institution_id=institution,
            target_id=request.id,
        )
    return request
