import uuid
from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import Group, Offering, Period, Section, SectionGroup
from app.academic.service import lock_configuration, require_manager
from app.classroom.models import Activity, Attempt
from app.gradebook.models import GradeEntry
from app.identity_access.models import now_utc
from app.students import models, repository, schemas, service
from app.tenancy.repository import audit


@dataclass
class Placement:
    record: models.StudentInstitutionRecord
    section: Section
    previous: models.SectionMembership | None
    groups: dict[uuid.UUID, Group]
    current: dict[uuid.UUID, models.Enrollment]
    old_only: set[uuid.UUID]
    retained_manual: set[uuid.UUID]


async def prepare(
    session, institution, record_id, data, *, lock=False, new_record=None
) -> Placement:
    record = new_record or await repository.record(
        session, institution, record_id, lock=lock
    )
    section = await session.scalar(
        select(Section)
        .join(Period, Period.id == Section.period_id)
        .where(
            Section.id == data.section_id,
            Section.institution_id == institution,
            Section.status == "active",
            Period.status == "active",
        )
    )
    if not record or record.status != "active" or not section:
        raise HTTPException(404, "Active student and section required")
    previous = await session.scalar(
        select(models.SectionMembership).where(
            models.SectionMembership.record_id == record_id,
            models.SectionMembership.institution_id == institution,
            models.SectionMembership.period_id == section.period_id,
            models.SectionMembership.ended_at.is_(None),
        )
    )
    expected = data.previous_id if isinstance(data, schemas.SectionTransferIn) else None
    if (previous.id if previous else None) != expected:
        raise HTTPException(409, "Current section does not match the request")
    if previous:
        source = await session.get(Section, previous.section_id)
        if source.id == section.id or source.level_id != section.level_id:
            raise HTTPException(422, "Sections must differ and share the same level")
    links = (
        await session.scalars(
            select(SectionGroup).where(
                SectionGroup.section_id == section.id,
                SectionGroup.institution_id == institution,
            )
        )
    ).all()
    required = {link.group_id for link in links if link.required}
    optional = {link.group_id for link in links if not link.required}
    if data.optional_groups - optional or data.excluded_groups - required:
        raise HTTPException(422, "Optional or excluded groups do not match the section")
    targets = (required - data.excluded_groups) | data.optional_groups
    old_only = set()
    retained_manual = set()
    if previous:
        old_only = (
            set(
                (
                    await session.scalars(
                        select(models.Enrollment.group_id)
                        .join(
                            models.SectionEnrollmentOrigin,
                            models.SectionEnrollmentOrigin.enrollment_id
                            == models.Enrollment.id,
                        )
                        .where(
                            models.SectionEnrollmentOrigin.membership_id == previous.id,
                            models.SectionEnrollmentOrigin.ended_at.is_(None),
                            models.SectionEnrollmentOrigin.institution_id
                            == institution,
                            models.Enrollment.status == "active",
                            models.Enrollment.manual_origin.is_(None),
                        )
                    )
                ).all()
            )
            - targets
        )
    if previous:
        retained_manual = (
            set(
                (
                    await session.scalars(
                        select(models.Enrollment.group_id)
                        .join(
                            models.SectionEnrollmentOrigin,
                            models.SectionEnrollmentOrigin.enrollment_id
                            == models.Enrollment.id,
                        )
                        .where(
                            models.SectionEnrollmentOrigin.membership_id == previous.id,
                            models.SectionEnrollmentOrigin.ended_at.is_(None),
                            models.SectionEnrollmentOrigin.institution_id
                            == institution,
                            models.Enrollment.status == "active",
                            models.Enrollment.manual_origin.is_not(None),
                        )
                    )
                ).all()
            )
            - targets
        )
    group_query = (
        select(Group)
        .where(
            Group.id.in_(targets | old_only),
            Group.institution_id == institution,
        )
        .order_by(Group.id)
    )
    if lock:
        group_query = group_query.with_for_update()
    groups = {group.id: group for group in (await session.scalars(group_query)).all()}
    current = {
        item.group_id: item
        for item in (
            await session.scalars(
                select(models.Enrollment).where(
                    models.Enrollment.record_id == record_id,
                    models.Enrollment.institution_id == institution,
                    models.Enrollment.group_id.in_(targets | old_only),
                    models.Enrollment.status == "active",
                )
            )
        ).all()
    }
    return Placement(
        record, section, previous, groups, current, old_only, retained_manual
    )


async def preview(
    session, placement: Placement, *, lock=False
) -> schemas.SectionTransferPreview:
    targets = placement.groups.keys() - placement.old_only
    added = targets - placement.current.keys()
    result = schemas.SectionTransferPreview(
        kept=sorted((targets & placement.current.keys()) | placement.retained_manual),
        closed=sorted(placement.old_only),
        added=sorted(added),
        conflicts=[],
    )
    for group_id in targets:
        group = placement.groups[group_id]
        offering = await session.get(Offering, group.offering_id)
        if group.status != "active" or not offering or offering.status != "active":
            result.conflicts.append("unavailable_group")
            break
    for group_id in added:
        occupied = await session.scalar(
            select(func.count(models.Enrollment.id)).where(
                models.Enrollment.group_id == group_id,
                models.Enrollment.status == "active",
            )
        )
        if (occupied or 0) >= placement.groups[group_id].capacity:
            result.conflicts.append("group_capacity")
            break
    if placement.old_only:
        if any(
            placement.groups[group_id].status == "closed"
            for group_id in placement.old_only
        ):
            result.conflicts.append("closed_group")
        result.conflicts.extend(
            await academic_conflicts(
                session,
                placement.section.institution_id,
                placement.record.linked_user_id,
                {
                    group_id: placement.current[group_id].id
                    for group_id in placement.old_only
                },
                lock=lock,
            )
        )
    return result


async def academic_conflicts(
    session, institution, linked_user, group_enrollment_ids, *, lock
):
    conflicts = []
    # Attempt creation locks the activity before checking access.
    if linked_user:
        activities_query = (
            select(Activity.id)
            .where(
                Activity.group_id.in_(group_enrollment_ids),
                Activity.institution_id == institution,
            )
            .order_by(Activity.id)
        )
        if lock:
            activities_query = activities_query.with_for_update()
        activity_ids = (await session.scalars(activities_query)).all()
        if await session.scalar(
            select(Attempt.id)
            .where(
                Attempt.activity_id.in_(activity_ids),
                Attempt.student_id == linked_user,
                Attempt.status == "in_progress",
                Attempt.expires_at > now_utc(),
            )
            .limit(1)
        ):
            conflicts.append("active_attempt")
    if await session.scalar(
        select(GradeEntry.id)
        .where(
            GradeEntry.enrollment_id.in_(list(group_enrollment_ids.values())),
            GradeEntry.status == "published",
        )
        .limit(1)
    ):
        conflicts.append("published_grade")
    return conflicts


async def preview_transfer(session, actor, institution, record_id, data):
    await require_manager(session, actor, institution)
    return await preview(session, await prepare(session, institution, record_id, data))


async def place(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.SectionPlacementIn,
):
    async with session.begin():
        await require_manager(session, actor, institution)
        await lock_configuration(session, institution)
        group_choices = {
            "optional": sorted(map(str, data.optional_groups)),
            "excluded": sorted(map(str, data.excluded_groups)),
        }
        if isinstance(data, schemas.SectionTransferIn):
            prior_result = await session.scalar(
                select(models.SectionMembership).where(
                    models.SectionMembership.previous_id == data.previous_id,
                    models.SectionMembership.record_id == record_id,
                    models.SectionMembership.institution_id == institution,
                )
            )
            if prior_result:
                if (
                    prior_result.section_id != data.section_id
                    or prior_result.reason != data.reason
                    or prior_result.group_choices != group_choices
                ):
                    raise HTTPException(
                        409, "Previous membership was already transferred"
                    )
                return prior_result
        placement = await prepare(session, institution, record_id, data, lock=True)
        change = await preview(session, placement, lock=True)
        if change.conflicts:
            raise HTTPException(409, detail=change.conflicts)
        return await apply_placement(
            session, actor, placement, data, change, group_choices
        )


async def apply_placement(session, actor, placement, data, change, group_choices):
    institution = placement.section.institution_id
    record_id = placement.record.id
    timestamp = now_utc()
    if placement.previous:
        await service.end_section_membership(session, placement.previous, timestamp)
        await session.flush()
    membership = models.SectionMembership(
        institution_id=institution,
        record_id=record_id,
        section_id=placement.section.id,
        period_id=placement.section.period_id,
        assigned_by=actor,
        reason=data.reason,
        previous_id=placement.previous.id if placement.previous else None,
        started_at=timestamp,
        group_choices=group_choices,
    )
    session.add(membership)
    await session.flush()
    for group_id in change.closed:
        await service.end_effective_enrollment(
            session,
            institution,
            placement.record,
            placement.current[group_id],
            "transferred",
            timestamp,
        )
    for group_id in change.kept + change.added:
        if group_id in placement.retained_manual:
            continue
        enrollment = placement.current.get(group_id)
        if enrollment is None:
            enrollment = await service.create_effective_enrollment(
                session,
                actor,
                institution,
                placement.record,
                placement.groups[group_id],
                None,
            )
        session.add(
            models.SectionEnrollmentOrigin(
                membership_id=membership.id,
                enrollment_id=enrollment.id,
                institution_id=institution,
                record_id=record_id,
            )
        )
    audit(
        session,
        actor,
        "academic.section.transferred"
        if placement.previous
        else "academic.section.placed",
        institution_id=institution,
        target_id=membership.id,
        reason=data.reason,
    )
    return membership


async def sync_section_link(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    link: SectionGroup,
    *,
    present: bool,
) -> None:
    membership = models.SectionMembership
    record = models.StudentInstitutionRecord
    rows = (
        await session.execute(
            select(membership, record)
            .join(record, record.id == membership.record_id)
            .where(
                membership.institution_id == institution,
                membership.section_id == link.section_id,
                membership.ended_at.is_(None),
                record.status == "active",
            )
            .order_by(record.id)
        )
    ).all()
    if not rows:
        return
    group = await session.scalar(
        select(Group)
        .where(Group.id == link.group_id, Group.institution_id == institution)
        .with_for_update()
    )
    if group is None:
        raise HTTPException(404, "Group unavailable")
    offering = await session.get(Offering, group.offering_id)
    period = await session.get(Period, offering.period_id) if offering else None
    if (
        group.status != "active"
        or offering is None
        or offering.status != "active"
        or period is None
        or period.status != "active"
    ):
        raise HTTPException(
            409, "Roster changes require an active group, offering and period"
        )
    origin = models.SectionEnrollmentOrigin
    enrollment_model = models.Enrollment
    group_key = str(group.id)
    for placement, student_record in rows:
        active = await session.scalar(
            select(enrollment_model).where(
                enrollment_model.institution_id == institution,
                enrollment_model.group_id == group.id,
                enrollment_model.record_id == student_record.id,
                enrollment_model.status == "active",
            )
        )
        cause = (
            await session.scalar(
                select(origin).where(
                    origin.membership_id == placement.id,
                    origin.institution_id == institution,
                    origin.enrollment_id == active.id,
                    origin.ended_at.is_(None),
                )
            )
            if active
            else None
        )
        choices = placement.group_choices
        desired = present and (
            group_key not in choices["excluded"]
            if link.required
            else group_key in choices["optional"]
        )
        if desired and not cause:
            if active is None:
                active = await service.create_effective_enrollment(
                    session, actor, institution, student_record, group, None
                )
            session.add(
                origin(
                    institution_id=institution,
                    record_id=student_record.id,
                    membership_id=placement.id,
                    enrollment_id=active.id,
                )
            )
        elif not desired and cause and active:
            timestamp = now_utc()
            if active.manual_origin is None:
                conflicts = await academic_conflicts(
                    session,
                    institution,
                    student_record.linked_user_id,
                    {group.id: active.id},
                    lock=True,
                )
                if conflicts:
                    raise HTTPException(409, detail=conflicts)
                await service.end_effective_enrollment(
                    session, institution, student_record, active, "withdrawn", timestamp
                )
            cause.ended_at = timestamp
