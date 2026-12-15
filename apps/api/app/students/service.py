import uuid

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import Group, Offering, Period, Program
from app.academic.service import lock_configuration, require_manager
from app.attendance.models import AttendanceEntry, AttendanceJustification, ClassSession
from app.classroom.models import Activity, Participant
from app.gradebook.models import GradeEntry, GradeItem
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Role,
    now_utc,
)
from app.identity_access.policies import require_institution
from app.students import models, repository, schemas
from app.tenancy.models import Institution
from app.tenancy.repository import audit


async def require_records_admin(session, actor, institution):
    await require_manager(session, actor, institution)
    role = await session.scalar(
        select(Role.id)
        .join(InstitutionMembershipRole, InstitutionMembershipRole.role_id == Role.id)
        .join(
            InstitutionMembership,
            InstitutionMembership.id == InstitutionMembershipRole.membership_id,
        )
        .where(
            InstitutionMembership.user_id == actor,
            InstitutionMembership.institution_id == institution,
            InstitutionMembership.status == "active",
            Role.scope_type == "institution",
            Role.name == "administrator",
        )
    )
    if role is None:
        raise HTTPException(403, "Institution administrator required")


async def create_student(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    data: schemas.StudentIn,
):
    async with session.begin():
        await require_manager(session, actor, institution)
        # Serialize links to an account within the institution.
        await session.scalar(
            select(Institution.id)
            .where(Institution.id == institution)
            .with_for_update()
        )
        if data.linked_user_id:
            membership = await repository.student_member(
                session, institution, data.linked_user_id
            )
            if membership is None:
                raise HTTPException(
                    422, "Linked account needs an active student membership"
                )
            duplicate = await session.scalar(
                select(models.StudentInstitutionRecord.id).where(
                    models.StudentInstitutionRecord.institution_id == institution,
                    models.StudentInstitutionRecord.linked_user_id
                    == data.linked_user_id,
                )
            )
            if duplicate:
                raise HTTPException(409, "Account already linked to a student")
        student = models.Student()
        session.add(student)
        await session.flush()
        record = models.StudentInstitutionRecord(
            institution_id=institution,
            student_id=student.id,
            linked_user_id=data.linked_user_id,
            display_name=data.display_name,
        )
        session.add(record)
        await session.flush()
        audit(
            session,
            actor,
            "student.created",
            institution_id=institution,
            target_id=record.id,
        )
    return record


def record_snapshot(record: models.StudentInstitutionRecord) -> dict:
    return {
        "display_name": record.display_name,
        "status": record.status,
        "linked_user_id": str(record.linked_user_id) if record.linked_user_id else None,
    }


async def update_student(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.StudentUpdate,
) -> models.StudentInstitutionRecord:
    async with session.begin():
        await require_records_admin(session, actor, institution)
        await session.scalar(
            select(Institution.id)
            .where(Institution.id == institution)
            .with_for_update()
        )
        record = await repository.record(session, institution, record_id, lock=True)
        if record is None:
            raise HTTPException(404, "Student unavailable")
        if record.status == "transferred":
            raise HTTPException(409, "Transferred record requires formal recovery")
        before = record_snapshot(record)
        old_user = record.linked_user_id
        new_user = old_user
        if "linked_user_id" in data.model_fields_set:
            new_user = data.linked_user_id
            if old_user and new_user and old_user != new_user:
                raise HTTPException(409, "Unlink and verify the new account separately")
            if new_user and new_user != old_user:
                if not await repository.student_member(session, institution, new_user):
                    raise HTTPException(422, "Active student membership required")
                duplicate = await session.scalar(
                    select(models.StudentInstitutionRecord.id).where(
                        models.StudentInstitutionRecord.institution_id == institution,
                        models.StudentInstitutionRecord.linked_user_id == new_user,
                        models.StudentInstitutionRecord.id != record.id,
                    )
                )
                if duplicate:
                    raise HTTPException(409, "Account already linked to a student")
            record.linked_user_id = new_user
        if data.display_name is not None:
            record.display_name = data.display_name
        if data.status is not None:
            record.status = data.status
        after = record_snapshot(record)
        if after == before:
            raise HTTPException(409, "No change to student record")
        active = (
            await session.scalars(
                select(models.Enrollment)
                .where(
                    models.Enrollment.institution_id == institution,
                    models.Enrollment.record_id == record.id,
                    models.Enrollment.status == "active",
                )
                .with_for_update()
            )
        ).all()
        if record.status == "inactive":
            memberships = (
                await session.scalars(
                    select(models.SectionMembership).where(
                        models.SectionMembership.institution_id == institution,
                        models.SectionMembership.record_id == record.id,
                        models.SectionMembership.ended_at.is_(None),
                    )
                )
            ).all()
            for membership in memberships:
                await end_section_membership(session, membership, now_utc())
            for enrollment in active:
                enrollment.status = "withdrawn"
                enrollment.ended_at = now_utc()
        if old_user and (old_user != new_user or record.status == "inactive"):
            member = await session.scalar(
                select(InstitutionMembership).where(
                    InstitutionMembership.institution_id == institution,
                    InstitutionMembership.user_id == old_user,
                )
            )
            if member:
                for enrollment in active:
                    participant = await session.scalar(
                        select(Participant).where(
                            Participant.institution_id == institution,
                            Participant.group_id == enrollment.group_id,
                            Participant.membership_id == member.id,
                        )
                    )
                    if participant:
                        participant.status = "revoked"
        if new_user and new_user != old_user and record.status == "active":
            member = await repository.student_member(session, institution, new_user)
            if member is None:
                raise HTTPException(422, "Active student membership required")
            for enrollment in active:
                participant = await session.scalar(
                    select(Participant).where(
                        Participant.institution_id == institution,
                        Participant.group_id == enrollment.group_id,
                        Participant.membership_id == member.id,
                    )
                )
                if participant is None:
                    session.add(
                        Participant(
                            institution_id=institution,
                            group_id=enrollment.group_id,
                            membership_id=member.id,
                        )
                    )
                else:
                    participant.status = "active"
        session.add(
            models.StudentRecordRevision(
                institution_id=institution,
                record_id=record.id,
                old_payload=before,
                new_payload=after,
                reason=data.reason,
                changed_by=actor,
            )
        )
        await session.flush()
        audit(
            session,
            actor,
            "student.updated",
            institution_id=institution,
            target_id=record.id,
        )
    return record


async def create_effective_enrollment(
    session, actor, institution, record, group, origin
):
    occupied = await session.scalar(
        select(func.count(models.Enrollment.id)).where(
            models.Enrollment.group_id == group.id,
            models.Enrollment.status == "active",
        )
    )
    if (occupied or 0) >= group.capacity:
        raise HTTPException(409, "Group capacity reached")
    item = models.Enrollment(
        institution_id=institution,
        record_id=record.id,
        group_id=group.id,
        manual_origin=origin,
    )
    session.add(item)
    if record.linked_user_id:
        member = await repository.student_member(
            session, institution, record.linked_user_id
        )
        if member is None:
            raise HTTPException(409, "Linked account membership inactive")
        participant = await session.scalar(
            select(Participant).where(
                Participant.group_id == group.id,
                Participant.membership_id == member.id,
            )
        )
        if participant is None:
            participant = Participant(
                institution_id=institution,
                group_id=group.id,
                membership_id=member.id,
            )
            session.add(participant)
        participant.status = "active"
    await session.flush()
    audit(
        session,
        actor,
        "enrollment.created",
        institution_id=institution,
        target_id=item.id,
    )
    return item


async def enroll(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.EnrollmentIn,
):
    async with session.begin():
        await require_manager(session, actor, institution)
        await lock_configuration(session, institution)
        record = await repository.record(session, institution, record_id, lock=True)
        group = await session.scalar(
            select(Group)
            .where(
                Group.id == data.group_id,
                Group.institution_id == institution,
            )
            .with_for_update()
        )
        if (
            group is None
            or record is None
            or record.status != "active"
            or group.status != "active"
        ):
            raise HTTPException(404, "Student or group unavailable")
        offering = await session.get(Offering, group.offering_id)
        period = await session.get(Period, offering.period_id) if offering else None
        if (
            offering is None
            or offering.status != "active"
            or period is None
            or period.status != "active"
        ):
            raise HTTPException(409, "Offering or period closed")
        program = await session.get(Program, offering.program_id)
        if (
            not data.special_reason
            and program
            and program.organization_mode is not None
            and not program.allow_direct_enrollment
        ):
            raise HTTPException(409, "Direct enrollment is disabled for this program")
        origin = "special" if data.special_reason else "direct"
        duplicate = await session.scalar(
            select(models.Enrollment).where(
                models.Enrollment.record_id == record.id,
                models.Enrollment.group_id == group.id,
                models.Enrollment.status == "active",
            )
        )
        if duplicate is not None and duplicate.manual_origin is not None:
            raise HTTPException(409, "Student already enrolled in group")
        if duplicate is None:
            item = await create_effective_enrollment(
                session, actor, institution, record, group, origin
            )
        else:
            item = duplicate
            item.manual_origin = origin
        if data.special_reason:
            audit(
                session,
                actor,
                "enrollment.special",
                institution_id=institution,
                target_id=item.id,
                reason=data.special_reason,
            )
    return item


async def end_effective_enrollment(
    session, institution, record, item, status, timestamp
):
    item.status = status
    item.ended_at = timestamp
    if record and record.linked_user_id:
        member = await session.scalar(
            select(InstitutionMembership).where(
                InstitutionMembership.institution_id == institution,
                InstitutionMembership.user_id == record.linked_user_id,
            )
        )
        if member:
            participant = await session.scalar(
                select(Participant).where(
                    Participant.group_id == item.group_id,
                    Participant.membership_id == member.id,
                )
            )
            if participant:
                participant.status = "revoked"


async def end_section_membership(session, membership, timestamp):
    membership.ended_at = timestamp
    await session.execute(
        update(models.SectionEnrollmentOrigin)
        .where(
            models.SectionEnrollmentOrigin.membership_id == membership.id,
            models.SectionEnrollmentOrigin.institution_id == membership.institution_id,
            models.SectionEnrollmentOrigin.ended_at.is_(None),
        )
        .values(ended_at=timestamp)
    )


async def withdraw(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    enrollment_id: uuid.UUID,
):
    async with session.begin():
        await require_manager(session, actor, institution)
        await lock_configuration(session, institution)
        item = await session.scalar(
            select(models.Enrollment)
            .where(
                models.Enrollment.id == enrollment_id,
                models.Enrollment.institution_id == institution,
            )
            .with_for_update()
        )
        if item is None:
            raise HTTPException(404, "Enrollment unavailable")
        if item.status != "active":
            raise HTTPException(409, "Enrollment already ended")
        section_origin = await session.scalar(
            select(models.SectionEnrollmentOrigin.enrollment_id)
            .join(
                models.SectionMembership,
                models.SectionMembership.id
                == models.SectionEnrollmentOrigin.membership_id,
            )
            .where(
                models.SectionEnrollmentOrigin.enrollment_id == item.id,
                models.SectionEnrollmentOrigin.institution_id == institution,
                models.SectionEnrollmentOrigin.ended_at.is_(None),
                models.SectionMembership.ended_at.is_(None),
            )
            .limit(1)
        )
        if section_origin:
            raise HTTPException(
                409, "Enrollment is required by an active section membership"
            )
        record = await repository.record(session, institution, item.record_id)
        await end_effective_enrollment(
            session, institution, record, item, "withdrawn", now_utc()
        )
        audit(
            session,
            actor,
            "enrollment.withdrawn",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def link_guardian(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.GuardianLinkIn,
) -> models.GuardianLink:
    async with session.begin():
        await require_records_admin(session, actor, institution)
        if actor == data.guardian_user_id:
            raise HTTPException(403, "Guardian link requires independent verification")
        student_record = await repository.record(
            session, institution, record_id, lock=True
        )
        if student_record is None:
            raise HTTPException(404, "Student unavailable")
        if not await repository.guardian_member(
            session, institution, data.guardian_user_id
        ):
            raise HTTPException(422, "Active guardian membership required")
        existing = await session.scalar(
            select(models.GuardianLink.id).where(
                models.GuardianLink.record_id == record_id,
                models.GuardianLink.guardian_user_id == data.guardian_user_id,
            )
        )
        if existing:
            raise HTTPException(409, "Guardian link already exists")
        link = models.GuardianLink(
            institution_id=institution,
            record_id=record_id,
            guardian_user_id=data.guardian_user_id,
            relationship_type=data.relationship_type,
            evidence_ref=data.evidence_ref,
            can_view_attendance=data.can_view_attendance,
            can_view_grades=data.can_view_grades,
            verified_by=actor,
        )
        session.add(link)
        await session.flush()
        audit(
            session,
            actor,
            "guardian.linked",
            institution_id=institution,
            target_id=link.id,
        )
    return link


async def update_guardian_link(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    link_id: uuid.UUID,
    data: schemas.GuardianLinkUpdate,
) -> models.GuardianLink:
    async with session.begin():
        await require_records_admin(session, actor, institution)
        link = await repository.guardian_link(session, institution, link_id, lock=True)
        if link is None:
            raise HTTPException(404, "Guardian link unavailable")
        if actor == link.guardian_user_id:
            raise HTTPException(403, "Guardian link requires independent verification")
        if not await repository.guardian_member(
            session, institution, link.guardian_user_id
        ):
            raise HTTPException(409, "Active guardian membership required")
        link.relationship_type = data.relationship_type
        link.evidence_ref = data.evidence_ref
        link.can_view_attendance = data.can_view_attendance
        link.can_view_grades = data.can_view_grades
        link.status = "active"
        link.revoked_at = None
        link.revoked_by = None
        link.verified_by = actor
        link.verified_at = now_utc()
        audit(
            session,
            actor,
            "guardian.updated",
            institution_id=institution,
            target_id=link.id,
        )
    return link


async def revoke_guardian_link(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    link_id: uuid.UUID,
) -> models.GuardianLink:
    async with session.begin():
        await require_records_admin(session, actor, institution)
        link = await repository.guardian_link(session, institution, link_id, lock=True)
        if link is None:
            raise HTTPException(404, "Guardian link unavailable")
        if link.status != "active":
            raise HTTPException(409, "Guardian link already revoked")
        link.status = "revoked"
        link.revoked_by = actor
        link.revoked_at = now_utc()
        audit(
            session,
            actor,
            "guardian.revoked",
            institution_id=institution,
            target_id=link.id,
        )
    return link


async def require_guardian_access(
    session: AsyncSession, actor: uuid.UUID, institution: uuid.UUID
) -> None:
    await require_institution(session, actor, institution, "students:read_linked")
    tenant = await session.get(Institution, institution)
    if tenant is None or tenant.status != "active":
        raise HTTPException(404, "Institution unavailable")


async def require_guardian_link(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    record_id: uuid.UUID,
    *,
    attendance: bool = False,
    grades: bool = False,
) -> models.GuardianLink:
    await require_guardian_access(session, actor, institution)
    link = await session.scalar(
        select(models.GuardianLink).where(
            *repository.verified_guardian_links(institution, actor),
            models.GuardianLink.record_id == record_id,
        )
    )
    if (
        link is None
        or (attendance and not link.can_view_attendance)
        or (grades and not link.can_view_grades)
    ):
        raise HTTPException(403, "Guardian access denied")
    return link


async def own_student_record(
    session: AsyncSession, actor: uuid.UUID, institution: uuid.UUID
) -> models.StudentInstitutionRecord:
    tenant = await session.get(Institution, institution)
    if tenant is None or tenant.status != "active":
        raise HTTPException(404, "Institution unavailable")
    if not await repository.student_member(session, institution, actor):
        raise HTTPException(403, "Active student membership required")
    record = await session.scalar(
        select(models.StudentInstitutionRecord).where(
            models.StudentInstitutionRecord.institution_id == institution,
            models.StudentInstitutionRecord.linked_user_id == actor,
        )
    )
    if record is None:
        raise HTTPException(404, "Student record unavailable")
    return record


async def attendance_for_record(
    session: AsyncSession, institution: uuid.UUID, record_id: uuid.UUID
) -> list[schemas.LinkedAttendanceOut]:
    rows = (
        await session.execute(
            select(
                ClassSession.occurs_on,
                AttendanceEntry.status,
                AttendanceJustification.status,
            )
            .join(AttendanceEntry, AttendanceEntry.session_id == ClassSession.id)
            .join(
                models.Enrollment, models.Enrollment.id == AttendanceEntry.enrollment_id
            )
            .outerjoin(
                AttendanceJustification,
                AttendanceJustification.entry_id == AttendanceEntry.id,
            )
            .where(
                ClassSession.institution_id == institution,
                AttendanceEntry.institution_id == institution,
                models.Enrollment.institution_id == institution,
                models.Enrollment.record_id == record_id,
            )
            .order_by(ClassSession.occurs_on.desc())
        )
    ).all()
    return [
        schemas.LinkedAttendanceOut.model_validate(
            {
                "occurs_on": occurs_on,
                "status": status,
                "justified": decision == "accepted",
            }
        )
        for occurs_on, status, decision in rows
    ]


async def grades_for_record(
    session: AsyncSession, institution: uuid.UUID, record_id: uuid.UUID
) -> list[schemas.PublishedGradeOut]:
    rows = (
        await session.execute(
            select(GradeEntry, GradeItem, Activity.content)
            .join(GradeItem, GradeItem.id == GradeEntry.item_id)
            .join(Activity, Activity.id == GradeItem.activity_id)
            .join(models.Enrollment, models.Enrollment.id == GradeEntry.enrollment_id)
            .where(
                GradeEntry.institution_id == institution,
                GradeItem.institution_id == institution,
                Activity.institution_id == institution,
                models.Enrollment.institution_id == institution,
                models.Enrollment.record_id == record_id,
                GradeEntry.status == "published",
            )
            .order_by(GradeEntry.recorded_at.desc())
        )
    ).all()
    return [
        schemas.PublishedGradeOut(
            group_id=grade.group_id,
            activity_id=item.activity_id,
            activity_title=str(content.get("title", "")),
            kind=str(content.get("kind", "")),
            points=grade.points,
            max_points=item.max_points,
            recorded_at=grade.recorded_at,
            feedback=grade.comment or None,
        )
        for grade, item, content in rows
    ]
