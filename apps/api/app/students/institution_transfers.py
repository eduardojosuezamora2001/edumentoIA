import uuid
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import exists, or_, select

from app.academic.models import Level, Period, Section
from app.academic.service import lock_configuration, require_manager
from app.core.config import get_settings
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    Role,
    now_utc,
)
from app.students import academic_record, models, repository, schemas, sections, service
from app.tenancy.models import Institution
from app.tenancy.repository import audit

Transfer = models.InstitutionTransfer
OPEN = ("requested", "awaiting_guardian_confirmation")


def pilot(*institutions):
    if not set(institutions) <= get_settings().transfer_pilot_institutions:
        raise HTTPException(404, "Institution transfers unavailable")


async def destinations(session, actor, institution, search):
    await require_manager(session, actor, institution)
    pilot(institution)
    return (
        await session.scalars(
            select(Institution)
            .where(
                Institution.id.in_(get_settings().transfer_pilot_institutions),
                Institution.id != institution,
                Institution.status == "active",
                or_(
                    Institution.name.icontains(search, autoescape=True),
                    Institution.official_code.icontains(search, autoescape=True),
                ),
            )
            .order_by(Institution.name, Institution.id)
            .limit(50)
        )
    ).all()


async def location(session, actor, institution, data):
    async with session.begin():
        await require_manager(session, actor, institution)
        pilot(institution)
        await lock_configuration(session, institution)
        center = await session.get(Institution, institution)
        center.map_coordinates = f"{data.latitude:.6f},{data.longitude:.6f}"
        audit(
            session,
            actor,
            "student.transfer_location_updated",
            institution_id=institution,
            target_id=institution,
        )
    return center


def section_options(institution):
    return (
        select(Section, Period.name, Level.name)
        .join(Period, Period.id == Section.period_id)
        .join(Level, Level.id == Section.level_id)
        .where(Section.institution_id == institution)
    )


def section_view(row):
    section, period, level = row
    return schemas.TransferSectionOut(
        id=section.id, name=section.name, period=period, level=level
    )


async def available_sections(session, actor, institution):
    await require_manager(session, actor, institution)
    pilot(institution)
    rows = await session.execute(
        section_options(institution)
        .where(Section.status == "active", Period.status == "active")
        .order_by(Period.starts_on.desc(), Level.name, Section.name)
    )
    return [section_view(row) for row in rows]


async def available_guardians(session, actor, institution, record_id):
    await require_manager(session, actor, institution)
    pilot(institution)
    rows = await session.execute(
        select(models.GuardianLink, Profile)
        .join(Profile, Profile.id == models.GuardianLink.guardian_user_id)
        .where(
            models.GuardianLink.record_id == record_id,
            models.GuardianLink.institution_id == institution,
            models.GuardianLink.guardian_user_id != actor,
            models.GuardianLink.status == "active",
            models.GuardianLink.verified_at.is_not(None),
            models.GuardianLink.verified_by != Profile.id,
            exists(
                select(InstitutionMembership.id)
                .join(
                    InstitutionMembershipRole,
                    InstitutionMembershipRole.membership_id == InstitutionMembership.id,
                )
                .join(Role, Role.id == InstitutionMembershipRole.role_id)
                .where(
                    InstitutionMembership.institution_id == institution,
                    InstitutionMembership.user_id == Profile.id,
                    InstitutionMembership.status == "active",
                    Role.scope_type == "institution",
                    Role.name == "guardian",
                )
            ),
        )
        .order_by(Profile.display_name, Profile.id)
    )
    return [
        schemas.TransferGuardianOut(
            id=link.id,
            name=profile.display_name or profile.email,
            relationship_type=link.relationship_type,
        )
        for link, profile in rows
    ]


async def view(session, transfer):
    record = await session.get(
        models.StudentInstitutionRecord, transfer.source_record_id
    )
    section = None
    if transfer.section_id:
        row = (
            await session.execute(
                section_options(transfer.destination_id).where(
                    Section.id == transfer.section_id
                )
            )
        ).one()
        section = section_view(row)
    return schemas.InstitutionTransferOut(
        id=transfer.id,
        student_name=record.display_name,
        source=await session.get(Institution, transfer.source_id),
        destination=await session.get(Institution, transfer.destination_id),
        section=section,
        status=transfer.status,
        created_at=transfer.created_at,
        expires_at=transfer.expires_at,
        decided_at=transfer.decided_at,
        expired=transfer.expires_at <= now_utc(),
        decision_note=transfer.decision_note,
        completed_at=transfer.completed_at,
    )


async def list_transfers(session, actor, institution, *, guardian=False, offset=0):
    if guardian:
        await service.require_guardian_access(session, actor, institution)
        query = (
            select(Transfer)
            .join(
                models.GuardianLink, models.GuardianLink.id == Transfer.guardian_link_id
            )
            .where(
                Transfer.source_id == institution,
                models.GuardianLink.record_id == Transfer.source_record_id,
                *repository.verified_guardian_links(institution, actor),
            )
        )
    else:
        await require_manager(session, actor, institution)
        pilot(institution)
        query = select(Transfer).where(
            or_(
                Transfer.source_id == institution,
                Transfer.destination_id == institution,
            )
        )
    allowed = get_settings().transfer_pilot_institutions
    rows = (
        await session.scalars(
            query.where(
                Transfer.source_id.in_(allowed), Transfer.destination_id.in_(allowed)
            )
            .order_by(Transfer.created_at.desc(), Transfer.id)
            .offset(offset)
            .limit(50)
        )
    ).all()
    return [await view(session, row) for row in rows]


async def find_transfer(session, transfer_id, institution, *, side, lock=False):
    scope = Transfer.destination_id if side == "destination" else Transfer.source_id
    query = select(Transfer).where(Transfer.id == transfer_id, scope == institution)
    transfer = await session.scalar(query.with_for_update() if lock else query)
    if transfer is None:
        raise HTTPException(404, "Transfer unavailable")
    pilot(transfer.source_id, transfer.destination_id)
    return transfer


async def verified_link(session, transfer, *, lock=False):
    source = await session.get(Institution, transfer.source_id)
    if not source or source.status != "active":
        raise HTTPException(409, "Source institution unavailable")
    link = await repository.guardian_link(
        session, transfer.source_id, transfer.guardian_link_id, lock=lock
    )
    if (
        link is None
        or link.record_id != transfer.source_record_id
        or link.status != "active"
        or not link.verified_at
        or link.verified_by == link.guardian_user_id
        or not await repository.guardian_member(
            session, transfer.source_id, link.guardian_user_id
        )
    ):
        raise HTTPException(403, "Verified guardian required")
    return link


def check_open(transfer, *statuses):
    if transfer.status not in statuses or transfer.expires_at <= now_utc():
        raise HTTPException(409, "Transfer is closed or expired")


async def request_transfer(session, actor, institution, data):
    pilot(institution, data.destination_id)
    if institution == data.destination_id:
        raise HTTPException(422, "Different destination required")
    async with session.begin():
        await require_manager(session, actor, institution)
        destination = await session.get(Institution, data.destination_id)
        if not destination or destination.status != "active":
            raise HTTPException(404, "Destination unavailable")
        record = await repository.record(
            session, institution, data.record_id, lock=True
        )
        if not record or record.status != "active":
            raise HTTPException(404, "Active student required")
        enrolled = exists().where(
            models.Enrollment.record_id == record.id,
            models.Enrollment.status == "active",
        )
        placed = exists().where(
            models.SectionMembership.record_id == record.id,
            models.SectionMembership.ended_at.is_(None),
        )
        if not await session.scalar(select(or_(enrolled, placed))):
            raise HTTPException(409, "Source enrollment unavailable")
        if await session.scalar(
            select(Transfer.id).where(
                Transfer.source_record_id == record.id,
                Transfer.status.in_(OPEN),
            )
        ):
            raise HTTPException(409, "An open transfer already exists")
        transfer = Transfer(
            source_id=institution,
            source_record_id=record.id,
            destination_id=destination.id,
            guardian_link_id=data.guardian_link_id,
            requested_by=actor,
            evidence_ref=data.evidence_ref,
            guardian_phone=data.guardian_phone,
            expires_at=now_utc() + timedelta(days=30),
        )
        link = await verified_link(session, transfer, lock=True)
        if link.guardian_user_id == actor:
            raise HTTPException(403, "Independent verification required")
        session.add(transfer)
        await session.flush()
        audit(
            session,
            actor,
            "student.transfer_requested",
            institution_id=institution,
            target_id=transfer.id,
        )
        result = await view(session, transfer)
    return result


async def review(session, actor, institution, transfer_id):
    async with session.begin():
        await require_manager(session, actor, institution)
        transfer = await find_transfer(
            session, transfer_id, institution, side="destination", lock=True
        )
        check_open(transfer, *OPEN)
        link = await verified_link(session, transfer, lock=True)
        source = await repository.record(
            session, transfer.source_id, transfer.source_record_id
        )
        if not source or source.status != "active":
            raise HTTPException(409, "Source enrollment unavailable")
        guardian = await session.get(Profile, link.guardian_user_id)
        audit(
            session,
            actor,
            "student.transfer_record_reviewed",
            institution_id=institution,
            target_id=transfer.id,
        )
        result = schemas.TransferReviewOut(
            record=await academic_record.details(session, source),
            guardian_name=guardian.display_name or guardian.email,
            guardian_phone=transfer.guardian_phone,
            relationship_type=link.relationship_type,
        )
    return result


async def enrollment_plan(
    session, transfer, source, section_id, reason, *, activate=False
):
    destination = await session.scalar(
        select(models.StudentInstitutionRecord)
        .where(
            models.StudentInstitutionRecord.student_id == source.student_id,
            models.StudentInstitutionRecord.institution_id == transfer.destination_id,
        )
        .with_for_update()
    )
    if destination is not None:
        if (
            destination.status == "active"
            or destination.linked_user_id != source.linked_user_id
        ):
            raise HTTPException(409, "Destination record requires reconciliation")
    else:
        if source.linked_user_id and await session.scalar(
            select(models.StudentInstitutionRecord.id).where(
                models.StudentInstitutionRecord.institution_id
                == transfer.destination_id,
                models.StudentInstitutionRecord.linked_user_id == source.linked_user_id,
            )
        ):
            raise HTTPException(409, "Destination record requires reconciliation")
        destination = models.StudentInstitutionRecord(
            id=uuid.uuid4(),
            student_id=source.student_id,
            institution_id=transfer.destination_id,
            display_name=source.display_name,
            linked_user_id=source.linked_user_id,
        )
    data = schemas.SectionPlacementIn(section_id=section_id, reason=reason)
    # Preview with a transient record so acceptance never changes enrollment.
    candidate = destination
    if not activate:
        candidate = models.StudentInstitutionRecord(id=destination.id, status="active")
    else:
        destination.status = "active"
    placement = await sections.prepare(
        session,
        transfer.destination_id,
        destination.id,
        data,
        lock=True,
        new_record=candidate,
    )
    change = await sections.preview(session, placement, lock=True)
    if not placement.groups or change.conflicts:
        raise HTTPException(
            409, "Destination section capacity or configuration unavailable"
        )
    return destination, data, placement, change


async def decide(session, actor, institution, transfer_id, data):
    async with session.begin():
        await require_manager(session, actor, institution)
        transfer = await find_transfer(
            session, transfer_id, institution, side="destination", lock=True
        )
        check_open(transfer, *OPEN)
        link = await verified_link(session, transfer, lock=True)
        if actor == link.guardian_user_id:
            raise HTTPException(403, "Independent decision required")
        if data.section_id:
            await lock_configuration(session, institution)
            source = await repository.record(
                session, transfer.source_id, transfer.source_record_id
            )
            if not source or source.status != "active":
                raise HTTPException(409, "Source enrollment unavailable")
            await enrollment_plan(
                session, transfer, source, data.section_id, "Transfer"
            )
        transfer.section_id = data.section_id
        transfer.status = (
            "awaiting_guardian_confirmation" if data.section_id else "rejected"
        )
        transfer.decided_by = actor
        transfer.decided_at = now_utc()
        transfer.decision_note = data.note
        audit(
            session,
            actor,
            "student.transfer_decided",
            institution_id=institution,
            target_id=transfer.id,
            reason=transfer.status,
        )
        result = await view(session, transfer)
    return result


async def cancel(session, actor, institution, transfer_id):
    async with session.begin():
        await require_manager(session, actor, institution)
        transfer = await find_transfer(
            session, transfer_id, institution, side="source", lock=True
        )
        if transfer.status not in OPEN:
            raise HTTPException(409, "Transfer is already closed")
        transfer.status = "cancelled"
        audit(
            session,
            actor,
            "student.transfer_cancelled",
            institution_id=institution,
            target_id=transfer.id,
        )
        result = await view(session, transfer)
    return result


async def ensure_membership(session, institution, actor, user_id, role_name):
    member = await session.scalar(
        select(InstitutionMembership)
        .where(
            InstitutionMembership.institution_id == institution,
            InstitutionMembership.user_id == user_id,
        )
        .with_for_update()
    )
    if member is None:
        member = InstitutionMembership(
            institution_id=institution, user_id=user_id, status="active"
        )
        session.add(member)
        await session.flush()
    elif member.status != "active":
        raise HTTPException(409, "Destination membership requires reconciliation")
    role_id = await session.scalar(
        select(Role.id).where(Role.scope_type == "institution", Role.name == role_name)
    )
    if role_id is None:
        raise HTTPException(409, "Destination role unavailable")
    if not await session.get(InstitutionMembershipRole, (member.id, role_id)):
        session.add(
            InstitutionMembershipRole(
                membership_id=member.id, role_id=role_id, granted_by=actor
            )
        )


async def confirm(session, actor, institution, transfer_id, decided_at):
    async with session.begin():
        await service.require_guardian_access(session, actor, institution)
        transfer = await find_transfer(
            session, transfer_id, institution, side="source", lock=True
        )
        for center in sorted((institution, transfer.destination_id)):
            await lock_configuration(session, center)
        source = await repository.record(
            session, institution, transfer.source_record_id, lock=True
        )
        link = await verified_link(session, transfer, lock=True)
        if link.guardian_user_id != actor:
            raise HTTPException(404, "Transfer unavailable")
        if transfer.status == "completed":
            return await view(session, transfer)
        check_open(transfer, "awaiting_guardian_confirmation")
        if transfer.decided_at != decided_at:
            raise HTTPException(409, "Destination decision changed")
        if (
            not source
            or source.status != "active"
            or not transfer.section_id
            or not transfer.decided_by
        ):
            raise HTTPException(409, "Source enrollment or destination unavailable")
        if source.linked_user_id and not await repository.student_member(
            session, institution, source.linked_user_id
        ):
            raise HTTPException(409, "Source student account requires reconciliation")
        enrollments = (
            await session.scalars(
                select(models.Enrollment)
                .where(
                    models.Enrollment.record_id == source.id,
                    models.Enrollment.institution_id == institution,
                    models.Enrollment.status == "active",
                )
                .order_by(models.Enrollment.id)
                .with_for_update()
            )
        ).all()
        memberships = (
            await session.scalars(
                select(models.SectionMembership)
                .where(
                    models.SectionMembership.record_id == source.id,
                    models.SectionMembership.institution_id == institution,
                    models.SectionMembership.ended_at.is_(None),
                )
                .with_for_update()
            )
        ).all()
        if not enrollments and not memberships:
            raise HTTPException(409, "Source enrollment unavailable")
        conflicts = await sections.academic_conflicts(
            session,
            institution,
            source.linked_user_id,
            {item.group_id: item.id for item in enrollments},
            lock=True,
        )
        if "active_attempt" in conflicts:
            raise HTTPException(409, "Student has an active assessment")
        destination, data, placement, change = await enrollment_plan(
            session,
            transfer,
            source,
            transfer.section_id,
            f"Transfer {transfer.id}",
            activate=True,
        )
        session.add(destination)
        await session.flush()
        if source.linked_user_id:
            await ensure_membership(
                session,
                transfer.destination_id,
                transfer.decided_by,
                source.linked_user_id,
                "student",
            )
        await ensure_membership(
            session, transfer.destination_id, transfer.decided_by, actor, "guardian"
        )
        existing = await session.scalar(
            select(models.GuardianLink)
            .where(
                models.GuardianLink.record_id == destination.id,
                models.GuardianLink.guardian_user_id == actor,
            )
            .with_for_update()
        )
        if existing is None:
            session.add(
                models.GuardianLink(
                    institution_id=transfer.destination_id,
                    record_id=destination.id,
                    guardian_user_id=actor,
                    relationship_type=link.relationship_type,
                    evidence_ref=f"transfer:{transfer.id}",
                    verified_by=transfer.decided_by,
                    can_view_attendance=link.can_view_attendance,
                    can_view_grades=link.can_view_grades,
                )
            )
        elif (
            existing.status != "active"
            or existing.verified_by == actor
            or not existing.verified_at
        ):
            raise HTTPException(
                409, "Destination guardian link requires reconciliation"
            )
        await session.flush()
        timestamp = now_utc()
        for membership in memberships:
            await service.end_section_membership(session, membership, timestamp)
        for enrollment in enrollments:
            await service.end_effective_enrollment(
                session, institution, source, enrollment, "transferred", timestamp
            )
        source.status = "transferred"
        await sections.apply_placement(
            session, actor, placement, data, change, {"optional": [], "excluded": []}
        )
        transfer.status = "completed"
        transfer.completed_at = timestamp
        for center in (institution, transfer.destination_id):
            audit(
                session,
                actor,
                "student.transfer_completed",
                institution_id=center,
                target_id=transfer.id,
            )
        result = await view(session, transfer)
    return result
