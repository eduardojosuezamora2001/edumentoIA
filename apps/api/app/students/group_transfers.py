from fastapi import HTTPException
from sqlalchemy import func, select

from app.academic.models import Group, Offering, Period
from app.academic.service import lock_configuration, require_manager
from app.identity_access.models import now_utc
from app.students import models as m
from app.students import repository, service
from app.students import schemas as s
from app.students.sections import academic_conflicts
from app.tenancy.repository import audit


async def prepare(session, institution, enrollment_id, destination_id, *, lock=False):
    origin = await session.scalar(
        select(m.Enrollment).where(
            m.Enrollment.id == enrollment_id,
            m.Enrollment.institution_id == institution,
            m.Enrollment.status == "active",
        )
    )
    if origin is None:
        raise HTTPException(404, "Active enrollment unavailable")
    record = await repository.record(session, institution, origin.record_id, lock=lock)
    groups_query = (
        select(Group)
        .where(
            Group.institution_id == institution,
            Group.id.in_((origin.group_id, destination_id)),
        )
        .order_by(Group.id)
    )
    if lock:
        groups_query = groups_query.with_for_update()
    groups = {group.id: group for group in (await session.scalars(groups_query)).all()}
    source, target = groups.get(origin.group_id), groups.get(destination_id)
    if (
        not record
        or record.status != "active"
        or not source
        or not target
        or source.id == target.id
        or source.offering_id != target.offering_id
    ):
        raise HTTPException(
            422, "Groups must be different and belong to the same offering"
        )
    section_origin = await session.scalar(
        select(m.SectionEnrollmentOrigin.enrollment_id)
        .join(
            m.SectionMembership,
            m.SectionMembership.id == m.SectionEnrollmentOrigin.membership_id,
        )
        .where(
            m.SectionEnrollmentOrigin.enrollment_id == origin.id,
            m.SectionEnrollmentOrigin.institution_id == institution,
            m.SectionEnrollmentOrigin.ended_at.is_(None),
            m.SectionMembership.ended_at.is_(None),
        )
        .limit(1)
    )
    if not origin.manual_origin or section_origin:
        raise HTTPException(409, "Enrollment requires the section workflow")
    offering = await session.get(Offering, source.offering_id)
    period = await session.get(Period, offering.period_id)
    destination = await session.scalar(
        select(m.Enrollment).where(
            m.Enrollment.record_id == record.id,
            m.Enrollment.group_id == target.id,
            m.Enrollment.institution_id == institution,
            m.Enrollment.status == "active",
        )
    )
    result = s.SectionTransferPreview(
        kept=[target.id] if destination else [],
        closed=[source.id],
        added=[] if destination else [target.id],
        conflicts=[],
    )
    if (
        source.status == "closed"
        or offering.status == "closed"
        or period.status == "closed"
    ):
        result.conflicts.append("closed_group")
    elif (
        target.status != "active"
        or offering.status != "active"
        or period.status != "active"
    ):
        result.conflicts.append("unavailable_group")
    if not destination:
        count = await session.scalar(
            select(func.count(m.Enrollment.id)).where(
                m.Enrollment.group_id == target.id,
                m.Enrollment.status == "active",
            )
        )
        if (count or 0) >= target.capacity:
            result.conflicts.append("group_capacity")
    result.conflicts.extend(
        await academic_conflicts(
            session,
            institution,
            record.linked_user_id,
            {source.id: origin.id},
            lock=lock,
        )
    )
    return record, origin, target, destination, result


async def preview(session, actor, institution, enrollment_id, data: s.GroupTransferIn):
    await require_manager(session, actor, institution)
    *_, result = await prepare(session, institution, enrollment_id, data.group_id)
    return result


async def confirm(session, actor, institution, enrollment_id, data: s.GroupTransferIn):
    async with session.begin():
        await require_manager(session, actor, institution)
        await lock_configuration(session, institution)
        previous = await session.scalar(
            select(m.GroupEnrollmentTransfer).where(
                m.GroupEnrollmentTransfer.source_id == enrollment_id,
                m.GroupEnrollmentTransfer.institution_id == institution,
            )
        )
        if previous:
            destination = await session.get(m.Enrollment, previous.destination_id)
            if destination.group_id == data.group_id and previous.reason == data.reason:
                return previous
            raise HTTPException(409, "Enrollment was already transferred")
        record, origin, target, destination, result = await prepare(
            session, institution, enrollment_id, data.group_id, lock=True
        )
        if result.conflicts:
            raise HTTPException(409, detail=result.conflicts)
        if destination:
            if destination.manual_origin is None:
                destination.manual_origin = origin.manual_origin
        else:
            destination = await service.create_effective_enrollment(
                session, actor, institution, record, target, origin.manual_origin
            )
        effective_at = now_utc()
        await service.end_effective_enrollment(
            session, institution, record, origin, "transferred", effective_at
        )
        transfer = m.GroupEnrollmentTransfer(
            source_id=origin.id,
            destination_id=destination.id,
            institution_id=institution,
            record_id=record.id,
            decided_by=actor,
            reason=data.reason,
            effective_at=effective_at,
        )
        session.add(transfer)
        audit(
            session,
            actor,
            "enrollment.group_transferred",
            institution_id=institution,
            target_id=origin.id,
            reason=data.reason,
        )
    return transfer
