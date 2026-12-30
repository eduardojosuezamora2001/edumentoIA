import hashlib
import logging
import uuid

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic import catalog_repository as repo
from app.academic import models as a
from app.academic import schemas as s
from app.academic.catalog_policy import (
    CATALOG_PERMISSION,
    compatible_grade,
    item_grades,
    publication_positions,
    validate_document_scope,
    validate_item_scope,
)
from app.academic.service import (
    lock_configuration,
    require_manager,
    scoped_reference,
    validate_relations,
)
from app.documents_rag import models as d
from app.documents_rag import service as curriculum
from app.documents_rag import storage
from app.identity_access.models import now_utc
from app.identity_access.policies import require_organization
from app.students.sections import sync_section_link
from app.tenancy.models import GoverningOrganization, Institution
from app.tenancy.repository import audit
from app.tenancy.staff_access import CENTRAL_ADMIN_PERMISSION
from app.tenancy.territorial_policy import require_central

REGULATION_PERMISSION = "academic_catalog:publish_regulation"
logger = logging.getLogger(__name__)


async def require_catalog_manager(session, actor, organization):
    await require_organization(
        session, actor, organization, CATALOG_PERMISSION, jurisdiction=None
    )


def regulation_key(organization, publication_id):
    return f"organization-regulations/{organization}/{publication_id}.pdf"


async def publish_regulation(
    session,
    actor,
    organization,
    item_id,
    position,
    data,
    payload,
    replaces=None,
):
    _, regulation = await _publish_regulation(
        session,
        actor,
        organization,
        item_id,
        position,
        data,
        payload,
        replaces=replaces,
    )
    return regulation


async def create_item_with_regulation(session, actor, organization, data, payload):
    details = s.CatalogItemIn.model_validate(
        data.model_dump(exclude={"evidence_ref", "level_position", "analyze_pdf"})
    )
    try:
        item, _ = await _publish_regulation(
            session,
            actor,
            organization,
            None,
            data.level_position,
            s.CatalogRegulationIn(title=data.code, evidence_ref=data.evidence_ref),
            payload,
            new_item=details,
            analyze_pdf=data.analyze_pdf,
        )
    except IntegrityError as exc:
        raise HTTPException(409, "Catalog code already exists") from exc
    return item


async def _publish_regulation(
    session,
    actor,
    organization,
    item_id,
    position,
    data,
    payload,
    *,
    new_item=None,
    replaces=None,
    analyze_pdf=True,
):
    publication_id = uuid.uuid4()
    key = regulation_key(organization, publication_id)
    upload_attempted = False
    try:
        async with session.begin():
            await require_organization(
                session, actor, organization, REGULATION_PERMISSION, jurisdiction=None
            )
            if new_item is not None:
                await require_catalog_manager(session, actor, organization)
                item = await _create_item(session, actor, organization, new_item)
            else:
                item = await session.scalar(
                    repo.organization_items(organization)
                    .where(a.OrganizationAcademicItem.id == item_id)
                    .with_for_update()
                )
            if item is None:
                raise HTTPException(404, "Catalog item unavailable")
            validate_document_scope(await repo.catalog_grades(session, item), position)
            active = await current_regulation(session, item.id)
            if (active.id if active else None) != replaces:
                raise HTTPException(409, "Classroom planning publication changed")
            if payload is None and active is not None:
                payload = await storage.download(
                    regulation_key(organization, active.id)
                )
            if (
                not payload
                or not payload.startswith(b"%PDF-")
                or b"%%EOF" not in payload[-2048:]
            ):
                raise HTTPException(415, "A PDF file is required")
            latest = await session.scalar(
                repo.regulation_versions(item.id)
                .where(a.CatalogRegulation.level_position == position)
                .order_by(a.CatalogRegulation.number.desc())
                .limit(1)
            )
            checksum = hashlib.sha256(payload).hexdigest()
            if (
                active
                and active.level_position == position
                and (active.checksum, active.title, active.evidence_ref)
                == (
                    checksum,
                    data.title,
                    data.evidence_ref,
                )
            ):
                if active.index_status == "failed":
                    active.index_status = "queued"
                    active.index_attempts = 0
                    active.index_available_at = now_utc()
                return item, active
            await retire_regulations(session, item.id)
            result = a.CatalogRegulation(
                id=publication_id,
                item_id=item.id,
                level_position=position,
                number=latest.number + 1 if latest else 1,
                title=data.title,
                evidence_ref=data.evidence_ref,
                checksum=checksum,
                size=len(payload),
                published_by=actor,
                index_status="queued" if analyze_pdf else "deferred",
            )
            session.add(result)
            audit(
                session,
                actor,
                "academic_catalog.regulation_published",
                organization_id=organization,
                target_id=publication_id,
                reason=f"item={item.id},level={position}",
            )
            await session.flush()
            upload_attempted = True
            await storage.upload(key, payload)
    except Exception:
        if upload_attempted:
            # A commit can fail after reaching PostgreSQL. Confirm rollback before cleanup.
            try:
                async with session.begin():
                    if await session.get(a.CatalogRegulation, publication_id) is None:
                        await storage.remove(key)
            except (HTTPException, SQLAlchemyError, OSError):
                logger.warning(
                    "Could not reconcile regulation object %s", publication_id
                )
        raise
    return item, result


async def retire_regulations(session, item_id):
    await session.execute(
        update(a.CatalogRegulation)
        .where(
            a.CatalogRegulation.item_id == item_id,
            a.CatalogRegulation.retired_at.is_(None),
        )
        .values(retired_at=func.now())
    )


async def remove_regulation(session, actor, organization, item_id, publication_id):
    async with session.begin():
        await require_organization(
            session, actor, organization, REGULATION_PERMISSION, jurisdiction=None
        )
        item = await session.scalar(
            repo.organization_items(organization)
            .where(a.OrganizationAcademicItem.id == item_id)
            .with_for_update()
        )
        if item is None:
            raise HTTPException(404, "Catalog item unavailable")
        active = await current_regulation(session, item.id)
        if active is None or active.id != publication_id:
            raise HTTPException(409, "Classroom planning publication changed")
        await retire_regulations(session, item.id)
        audit(
            session,
            actor,
            "academic_catalog.regulation_retired",
            organization_id=organization,
            target_id=publication_id,
        )


async def current_regulation(session, item_id, positions=None):
    regulation = a.CatalogRegulation
    query = repo.regulation_versions(item_id).where(regulation.retired_at.is_(None))
    if positions is not None:
        query = query.where(regulation.level_position.in_(positions))
    return await session.scalar(
        query.order_by(regulation.published_at.desc(), regulation.id).limit(1)
    )


async def queue_planning_analysis(session, actor, organization, item_id, version_id):
    async with session.begin():
        await require_organization(
            session, actor, organization, REGULATION_PERMISSION, jurisdiction=None
        )
        item = await session.scalar(
            repo.organization_items(organization)
            .where(a.OrganizationAcademicItem.id == item_id)
            .with_for_update()
        )
        if item is None:
            raise HTTPException(404, "Catalog item unavailable")
        version = await session.get(
            a.CatalogRegulation, version_id, with_for_update=True
        )
        if (
            version is None
            or version.item_id != item.id
            or version.retired_at is not None
        ):
            raise HTTPException(409, "Classroom planning publication changed")
        if version.index_status in ("deferred", "failed", "needs_review"):
            await session.execute(
                delete(a.CatalogPlanningFragment).where(
                    a.CatalogPlanningFragment.regulation_id == version.id
                )
            )
            version.index_status = "queued"
            version.index_attempts = 0
            version.index_token = None
            version.index_available_at = now_utc()
        elif version.index_status == "ready" and version.grade_summaries is not None:
            version.grade_summaries = None
            version.index_attempts = 0
            version.index_available_at = now_utc()
        return version


async def planning_analysis(session, actor, organization, item_id):
    await require_catalog_manager(session, actor, organization)
    item = await session.scalar(
        repo.organization_items(organization).where(
            a.OrganizationAcademicItem.id == item_id
        )
    )
    if item is None:
        raise HTTPException(404, "Catalog item unavailable")
    regulation = await current_regulation(session, item.id)
    if regulation is None:
        return s.PlanningAnalysisOut(regulation=None, summaries={})

    summaries = regulation.grade_summaries
    return s.PlanningAnalysisOut(
        regulation=s.CatalogRegulationOut.model_validate(regulation),
        summaries={int(grade): topics for grade, topics in (summaries or {}).items()},
        summary_status=(
            None
            if regulation.index_status != "ready"
            else "pending"
            if summaries is None
            else "ready"
            if summaries
            else "failed"
        ),
    )


async def resolved_regulation(session, context):
    row = (await session.execute(context)).one_or_none()
    if row is None:
        return None, None
    item, position, organization_type = row
    grades = item_grades(organization_type, item.cycle_code, item.grade_position)
    if not compatible_grade(grades, position):
        return item, None
    positions = publication_positions(grades, position)
    return item, await current_regulation(session, item.id, positions)


async def classroom_catalog_details(session, actor, institution, group):
    await curriculum.permit(session, actor, institution)
    await curriculum.teacher_group(session, actor, institution, group)
    context = (
        repo.regulation_context(institution)
        .join(a.Offering, a.Offering.program_subject_id == a.ProgramSubject.id)
        .join(a.Group, a.Group.offering_id == a.Offering.id)
        .where(a.Group.id == group, a.Group.institution_id == institution)
    )
    return await resolved_regulation(session, context)


async def classroom_regulation(session, actor, institution, group):
    item, regulation = await classroom_catalog_details(
        session, actor, institution, group
    )
    return (
        item.organization_id if item is not None and regulation is not None else None
    ), regulation


async def adopted_regulation(session, actor, institution, program_subject):
    await institution_organization(session, actor, institution)
    item, regulation = await resolved_regulation(
        session,
        repo.regulation_context(institution).where(
            a.ProgramSubject.id == program_subject
        ),
    )
    return (
        item.organization_id if item is not None and regulation is not None else None
    ), regulation


async def institution_organization(session, actor, institution):
    await require_manager(session, actor, institution)
    tenant = await session.get(Institution, institution)
    org = await session.get(GoverningOrganization, tenant.governing_organization_id)
    if org is None or org.status != "active":
        raise HTTPException(409, "Active governing organization required")
    return org.id


async def require_organization_adoption(session, actor, organization, institution):
    await require_central(session, actor, organization, CENTRAL_ADMIN_PERMISSION)
    await require_catalog_manager(session, actor, organization)
    tenant = await session.get(Institution, institution)
    if tenant is None or tenant.governing_organization_id != organization:
        raise HTTPException(404, "Institution unavailable")


async def save_default(session, actor, organization, item, data):
    validate_document_scope(
        await repo.catalog_grades(session, item), data.level_position
    )
    version = await session.scalar(
        repo.published_sources(organization).where(d.Version.id == data.version_id)
    )
    if version is None:
        raise HTTPException(
            422, "Published official source from this organization required"
        )
    ref = await repo.catalog_reference(session, item.id, data.level_position)
    if ref is None:
        session.add(
            a.OrganizationAcademicReference(
                item_id=item.id,
                level_position=data.level_position,
                version_id=version.id,
            )
        )
    else:
        ref.version_id = version.id
    audit(
        session,
        actor,
        "academic_catalog.reference_set",
        organization_id=organization,
        target_id=item.id,
        reason=f"level={data.level_position},version={version.id}",
    )


async def create_item(session, actor, organization, data):
    try:
        async with session.begin():
            await require_catalog_manager(session, actor, organization)
            item = await _create_item(session, actor, organization, data)
            if data.reference is not None:
                await save_default(session, actor, organization, item, data.reference)
    except IntegrityError as exc:
        raise HTTPException(409, "Catalog code already exists") from exc
    return item


async def _create_item(session, actor, organization, data):
    owner = await session.get(GoverningOrganization, organization)
    validate_item_scope(owner.organization_type, data.cycle_code, data.grade_position)
    item = a.OrganizationAcademicItem(
        organization_id=organization, **data.model_dump(exclude={"reference"})
    )
    session.add(item)
    await session.flush()
    audit(
        session,
        actor,
        "academic_catalog.item_created",
        organization_id=organization,
        target_id=item.id,
    )
    return item


async def update_item(
    session, actor, organization, item_id, data: s.CatalogItemDetails
):
    try:
        async with session.begin():
            await require_catalog_manager(session, actor, organization)
            item = await session.scalar(
                repo.organization_items(organization)
                .where(a.OrganizationAcademicItem.id == item_id)
                .with_for_update()
            )
            if item is None:
                raise HTTPException(404, "Catalog item unavailable")
            owner = await session.get(GoverningOrganization, organization)
            validate_item_scope(
                owner.organization_type, data.cycle_code, data.grade_position
            )
            if (item.kind, item.cycle_code, item.grade_position) != (
                data.kind,
                data.cycle_code,
                data.grade_position,
            ) and await catalog_item_in_use(session, item.id):
                raise HTTPException(409, "Catalog classification is in use")
            for field, value in data.model_dump().items():
                setattr(item, field, value)
            await session.flush()
            audit(
                session,
                actor,
                "academic_catalog.item_updated",
                organization_id=organization,
                target_id=item.id,
            )
    except IntegrityError as exc:
        raise HTTPException(409, "Catalog code already exists") from exc
    return item


async def catalog_item_in_use(session, item_id):
    links = (
        a.Subject.organization_item_id,
        a.OrganizationAcademicReference.item_id,
        a.CatalogRegulation.item_id,
        a.CatalogClassroom.item_id,
    )
    return await session.scalar(
        select(
            or_(*(select(column).where(column == item_id).exists() for column in links))
        )
    )


async def delete_item(session, actor, organization, item_id):
    try:
        async with session.begin():
            await require_catalog_manager(session, actor, organization)
            item = await session.scalar(
                repo.organization_items(organization)
                .where(a.OrganizationAcademicItem.id == item_id)
                .with_for_update()
            )
            if item is None:
                raise HTTPException(404, "Catalog item unavailable")
            if await catalog_item_in_use(session, item_id):
                raise HTTPException(409, "Catalog item is in use")
            audit(
                session,
                actor,
                "academic_catalog.item_deleted",
                organization_id=organization,
                target_id=item_id,
                reason=f"code={item.code}",
            )
            await session.delete(item)
    except IntegrityError as exc:
        raise HTTPException(409, "Catalog item is in use") from exc


async def set_default(session, actor, organization, item_id, data):
    async with session.begin():
        await require_catalog_manager(session, actor, organization)
        item = await session.scalar(
            repo.organization_items(organization)
            .where(a.OrganizationAcademicItem.id == item_id)
            .with_for_update()
        )
        if item is None:
            raise HTTPException(404, "Catalog item unavailable")
        await save_default(session, actor, organization, item, data)


async def adopt(
    session, actor, institution, data: s.CatalogAdoptionIn, *, organization=None
):
    try:
        async with session.begin():
            if organization is None:
                organization = await institution_organization(
                    session, actor, institution
                )
            else:
                await require_organization_adoption(
                    session, actor, organization, institution
                )
            await lock_configuration(session, institution)
            item = await session.scalar(
                repo.organization_items(organization)
                .where(a.OrganizationAcademicItem.id == data.item_id)
                .with_for_update()
            )
            if item is None:
                raise HTTPException(404, "Catalog item unavailable")
            program = await scoped_reference(
                session, a.Program, institution, data.program_id
            )
            if program.status == "archived":
                raise HTTPException(409, "Archived program")
            subject = await session.scalar(
                select(a.Subject).where(
                    a.Subject.institution_id == institution,
                    a.Subject.organization_item_id == item.id,
                )
            )
            if data.existing_subject_id is not None:
                existing = await scoped_reference(
                    session, a.Subject, institution, data.existing_subject_id
                )
                if (
                    subject is not None and subject.id != existing.id
                ) or existing.organization_item_id not in (None, item.id):
                    raise HTTPException(409, "Subject already linked to a catalog item")
                subject = existing
            if subject is None:
                subject = a.Subject(
                    institution_id=institution,
                    code=item.code,
                    name=item.name,
                    status="active",
                )
                session.add(subject)
            if subject.status != "active":
                raise HTTPException(409, "Active subject required")
            if subject.id is not None and subject.organization_item_id is None:
                grades = await repo.catalog_grades(session, item)
                if grades:
                    positions = await session.scalars(
                        select(a.Level.position)
                        .select_from(a.ProgramSubject)
                        .outerjoin(a.Level, a.Level.id == a.ProgramSubject.level_id)
                        .where(a.ProgramSubject.subject_id == subject.id)
                    )
                    if any(
                        not compatible_grade(grades, position) for position in positions
                    ):
                        raise HTTPException(
                            409,
                            "Existing subject has levels outside the catalog cycle or grade",
                        )
            subject.organization_item_id = item.id
            await session.flush()
            values = {
                "program_id": data.program_id,
                "level_id": data.level_id,
                "subject_id": subject.id,
            }
            await validate_relations(session, institution, "program-subjects", values)
            result = await session.scalar(
                select(a.ProgramSubject).filter_by(institution_id=institution, **values)
            )
            if result is None:
                result = a.ProgramSubject(institution_id=institution, **values)
                session.add(result)
                await session.flush()
            audit(
                session,
                actor,
                "academic_catalog.item_adopted",
                organization_id=organization,
                institution_id=institution,
                target_id=result.id,
            )
    except IntegrityError as exc:
        raise HTTPException(
            409, "Subject code in use. Select the existing subject explicitly."
        ) from exc
    return result


async def classroom_context(session, institution, data, program_subject):
    if data.section_id is not None:
        section = await scoped_reference(
            session, a.Section, institution, data.section_id
        )
        if (
            section.status != "active"
            or section.program_id != program_subject.program_id
            or section.level_id != program_subject.level_id
        ):
            raise HTTPException(422, "Subject is incompatible with the section")
        period_id, code = section.period_id, section.code
    else:
        section = None
        period_id, code = data.period_id, data.code
        program = await scoped_reference(
            session, a.Program, institution, program_subject.program_id
        )
        if (
            program.organization_mode not in ("course_based", "hybrid")
            or not program.allow_direct_enrollment
        ):
            raise HTTPException(422, "Program does not allow direct enrollment")
    period = await scoped_reference(session, a.Period, institution, period_id)
    if period.status != "active" or period.program_id != program_subject.program_id:
        raise HTTPException(409, "An active period of this program is required")
    return section, period, code


async def provision_group(session, actor, institution, data, program_subject):
    section, period, code = await classroom_context(
        session, institution, data, program_subject
    )
    campus = await scoped_reference(session, a.Campus, institution, data.campus_id)
    if campus.status != "active":
        raise HTTPException(409, "Active campus required")
    offering = await session.scalar(
        select(a.Offering).filter_by(
            institution_id=institution,
            program_subject_id=program_subject.id,
            period_id=period.id,
        )
    )
    if offering is None:
        offering = a.Offering(
            institution_id=institution,
            program_subject_id=program_subject.id,
            program_id=period.program_id,
            period_id=period.id,
            status="active",
        )
        session.add(offering)
        await session.flush()
    if offering.status == "closed":
        raise HTTPException(409, "Offering is closed")
    groups = await repo.reusable_classrooms(session, offering.id, code, data.section_id)
    if len(groups) > 1:
        raise HTTPException(409, "Multiple existing classrooms require resolution")
    group = groups[0] if groups else None
    if group is None:
        group = a.Group(
            institution_id=institution,
            offering_id=offering.id,
            campus_id=campus.id,
            code=code,
            capacity=data.capacity,
            status="active",
        )
        session.add(group)
        await session.flush()
    if group.status == "closed" or group.campus_id != campus.id:
        raise HTTPException(
            409, "Existing classroom is closed or belongs to a different campus"
        )
    offering.status = group.status = "active"
    if section is not None:
        link = await session.scalar(
            select(a.SectionGroup).filter_by(
                institution_id=institution, group_id=group.id, section_id=section.id
            )
        )
        if link is None:
            link = a.SectionGroup(
                institution_id=institution,
                group_id=group.id,
                section_id=section.id,
                required=True,
            )
            session.add(link)
            await session.flush()
        await sync_section_link(session, actor, institution, link, present=True)
    return group


async def assign_classroom(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    data: s.CatalogClassroomIn,
):
    try:
        async with session.begin():
            organization = await institution_organization(session, actor, institution)
            await lock_configuration(session, institution)
            return await _assign_classroom(
                session, actor, institution, organization, data
            )
    except IntegrityError as exc:
        raise HTTPException(
            409, "Classroom conflicts with an existing academic record"
        ) from exc


async def assign_section(session, actor, institution, data: s.SectionAssignmentsIn):
    try:
        async with session.begin():
            organization = await institution_organization(session, actor, institution)
            await lock_configuration(session, institution)
            return [
                await _assign_classroom(
                    session,
                    actor,
                    institution,
                    organization,
                    s.CatalogClassroomIn(
                        program_subject_id=subject_id,
                        section_id=data.section_id,
                        campus_id=data.campus_id,
                        membership_id=data.membership_id,
                        capacity=data.capacity,
                    ),
                    replace=data.replace,
                )
                for subject_id in data.program_subject_ids
            ]
    except IntegrityError as exc:
        raise HTTPException(
            409, "Classroom conflicts with an existing academic record"
        ) from exc


async def _assign_classroom(
    session, actor, institution, organization, data, *, replace=False
):
    program_subject = await scoped_reference(
        session, a.ProgramSubject, institution, data.program_subject_id
    )
    subject = await session.get(a.Subject, program_subject.subject_id)
    program = await session.get(a.Program, program_subject.program_id)
    if subject is None or program is None:
        raise HTTPException(422, "Academic context unavailable")
    item = (
        await session.get(a.OrganizationAcademicItem, subject.organization_item_id)
        if subject.organization_item_id
        else None
    )
    if (
        item is None
        or item.organization_id != organization
        or subject.status != "active"
        or program.status == "archived"
    ):
        raise HTTPException(422, "Active adopted catalog subject required")
    group = await provision_group(session, actor, institution, data, program_subject)
    values = {"group_id": group.id, "membership_id": data.membership_id}
    await validate_relations(session, institution, "teaching-assignments", values)
    assignment = await session.scalar(
        select(a.TeachingAssignment).filter_by(institution_id=institution, **values)
    )
    if assignment is None:
        assignment = a.TeachingAssignment(
            institution_id=institution, assigned_by=actor, **values
        )
        session.add(assignment)
    elif assignment.status != "active":
        await session.execute(
            delete(a.WeeklyClassBlock).where(
                a.WeeklyClassBlock.assignment_id == assignment.id
            )
        )
        assignment.status, assignment.assigned_by = "active", actor
    if replace:
        previous = await session.scalars(
            select(a.TeachingAssignment).where(
                a.TeachingAssignment.group_id == group.id,
                a.TeachingAssignment.institution_id == institution,
                a.TeachingAssignment.membership_id != data.membership_id,
                a.TeachingAssignment.status == "active",
            )
        )
        for prior in previous:
            prior.status = "ended"
            audit(
                session,
                actor,
                "academic.teaching_assignment_replaced",
                institution_id=institution,
                target_id=prior.id,
            )
    snapshot = await session.get(a.CatalogClassroom, group.id)
    if snapshot is None:
        snapshot = a.CatalogClassroom(
            group_id=group.id, institution_id=institution, item_id=item.id
        )
        session.add(snapshot)
    if snapshot.item_id != item.id:
        raise HTTPException(409, "Classroom already linked to a different subject")
    level = (
        await session.get(a.Level, program_subject.level_id)
        if program_subject.level_id
        else None
    )
    position = level.position if level else 0
    grades = await repo.catalog_grades(session, item)
    if not compatible_grade(grades, position):
        raise HTTPException(422, "Level is outside the catalog cycle or grade")
    positions = publication_positions(grades, position)
    regulation = await current_regulation(session, item.id, positions)
    if snapshot.version_id is None:
        for candidate in positions:
            ref = await repo.catalog_reference(session, item.id, candidate)
            if ref is not None and await session.scalar(
                repo.published_sources(organization).where(
                    d.Version.id == ref.version_id
                )
            ):
                snapshot.version_id = ref.version_id
                break
    await session.flush()
    audit(
        session,
        actor,
        "academic_catalog.classroom_assigned",
        organization_id=organization,
        institution_id=institution,
        target_id=group.id,
        reason=f"assignment={assignment.id}",
    )
    return s.CatalogClassroomOut(
        group_id=group.id,
        assignment_id=assignment.id,
        version_id=snapshot.version_id,
        has_regulation=regulation is not None,
    )


async def classroom_reference(session, actor, institution, group):
    await curriculum.permit(session, actor, institution)
    await curriculum.teacher_group(session, actor, institution, group)
    snapshot = await session.scalar(
        select(a.CatalogClassroom).filter_by(group_id=group, institution_id=institution)
    )
    if snapshot is None or snapshot.version_id is None:
        return snapshot, None
    tenant = await session.get(Institution, institution)
    item = await session.get(a.OrganizationAcademicItem, snapshot.item_id)
    if item.organization_id != tenant.governing_organization_id:
        return snapshot, None
    row = (
        await session.execute(
            repo.published_sources(item.organization_id).where(
                d.Version.id == snapshot.version_id
            )
        )
    ).one_or_none()
    return snapshot, row
