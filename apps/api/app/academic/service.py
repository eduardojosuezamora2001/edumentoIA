import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic import models, repository, schemas
from app.academic.catalog_policy import compatible_grade
from app.academic.catalog_repository import catalog_grades
from app.identity_access.models import (
    DirectorAssignment,
    InstitutionMembership,
    InstitutionMembershipRole,
    Role,
    RolePermission,
)
from app.identity_access.policies import require_institution
from app.students.models import SectionMembership
from app.tenancy.models import Institution
from app.tenancy.repository import audit

INPUTS = {
    "campuses": schemas.CampusIn,
    "programs": schemas.ProgramIn,
    "cycles": schemas.CycleIn,
    "sections": schemas.SectionIn,
    "section-groups": schemas.SectionGroupIn,
    "levels": schemas.LevelIn,
    "subjects": schemas.SubjectIn,
    "program-subjects": schemas.ProgramSubjectIn,
    "periods": schemas.PeriodIn,
    "offerings": schemas.OfferingIn,
    "groups": schemas.GroupIn,
    "teaching-assignments": schemas.AssignmentIn,
}


async def capabilities(
    session: AsyncSession, actor_id: uuid.UUID, institution_id: uuid.UUID
) -> dict[str, bool]:
    institution = await session.get(Institution, institution_id)
    if institution is None or institution.status != "active":
        raise HTTPException(404, "Institution unavailable")
    permissions = set(
        (
            await session.scalars(
                select(RolePermission.permission)
                .join(Role, Role.id == RolePermission.role_id)
                .join(
                    InstitutionMembershipRole,
                    InstitutionMembershipRole.role_id == Role.id,
                )
                .join(
                    InstitutionMembership,
                    InstitutionMembership.id == InstitutionMembershipRole.membership_id,
                )
                .where(
                    InstitutionMembership.user_id == actor_id,
                    InstitutionMembership.institution_id == institution_id,
                    InstitutionMembership.status == "active",
                    Role.scope_type == "institution",
                    RolePermission.permission.in_(
                        ["academic:manage", "groups:read_own"]
                    ),
                )
            )
        ).all()
    )
    if not permissions:
        raise HTTPException(403, "Permission denied")
    return {
        "manage": "academic:manage" in permissions,
        "my_groups": "groups:read_own" in permissions,
        "close_year": "academic:manage" in permissions
        and await is_current_director(session, actor_id, institution_id),
    }


async def is_current_director(
    session: AsyncSession, actor_id: uuid.UUID, institution_id: uuid.UUID
) -> bool:
    assignment = await session.scalar(
        select(DirectorAssignment.id)
        .join(
            InstitutionMembership,
            InstitutionMembership.id == DirectorAssignment.membership_id,
        )
        .where(
            DirectorAssignment.institution_id == institution_id,
            DirectorAssignment.ends_at.is_(None),
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.user_id == actor_id,
            InstitutionMembership.status == "active",
        )
    )
    return assignment is not None


async def require_manager(
    session: AsyncSession, actor_id: uuid.UUID, institution_id: uuid.UUID
):
    await require_institution(session, actor_id, institution_id, "academic:manage")
    institution = await session.get(Institution, institution_id)
    if institution is None or institution.status != "active":
        raise HTTPException(409, "Active institution required")


async def scoped_reference(
    session: AsyncSession, model: type, institution_id: uuid.UUID, item_id: uuid.UUID
):
    item = await repository.scoped(session, model, institution_id, item_id)
    if item is None:
        raise HTTPException(422, "Related resource unavailable in this institution")
    return item


async def lock_configuration(session: AsyncSession, institution_id: uuid.UUID) -> None:
    status = await session.scalar(
        select(Institution.status)
        .where(Institution.id == institution_id)
        .with_for_update()
    )
    if status != "active":
        raise HTTPException(409, "Active institution required")


async def require_empty_section(session, institution_id, section_id):
    if await session.scalar(
        select(SectionMembership.id)
        .where(
            SectionMembership.section_id == section_id,
            SectionMembership.institution_id == institution_id,
            SectionMembership.ended_at.is_(None),
        )
        .limit(1)
    ):
        raise HTTPException(409, "Section has active memberships")


async def validate_relations(
    session: AsyncSession, institution_id: uuid.UUID, resource: str, data: dict
):
    if resource in ("cycles", "levels", "periods"):
        await scoped_reference(
            session, models.Program, institution_id, data["program_id"]
        )
        if resource == "levels" and data.get("cycle_id") is not None:
            cycle = await scoped_reference(
                session, models.Cycle, institution_id, data["cycle_id"]
            )
            if cycle.program_id != data["program_id"]:
                raise HTTPException(422, "Cycle does not belong to program")
    elif resource == "program-subjects":
        subject = await scoped_reference(
            session, models.Subject, institution_id, data["subject_id"]
        )
        position = None
        if data["level_id"] is None:
            program = await scoped_reference(
                session, models.Program, institution_id, data["program_id"]
            )
            if program.organization_mode not in ("course_based", "hybrid"):
                raise HTTPException(422, "This program requires a level")
        else:
            level = await scoped_reference(
                session, models.Level, institution_id, data["level_id"]
            )
            if level.program_id != data["program_id"]:
                raise HTTPException(422, "Level does not belong to program")
            position = level.position
        if subject.organization_item_id is not None:
            item = await session.get(
                models.OrganizationAcademicItem, subject.organization_item_id
            )
            tenant = await session.get(Institution, institution_id)
            if (
                item is None
                or tenant is None
                or item.organization_id != tenant.governing_organization_id
                or not compatible_grade(await catalog_grades(session, item), position)
            ):
                raise HTTPException(422, "Level is outside the catalog cycle or grade")
    elif resource == "sections":
        program = await scoped_reference(
            session, models.Program, institution_id, data["program_id"]
        )
        period = await scoped_reference(
            session, models.Period, institution_id, data["period_id"]
        )
        level = await scoped_reference(
            session, models.Level, institution_id, data["level_id"]
        )
        if (
            program.organization_mode not in ("section_based", "hybrid")
            or period.program_id != program.id
            or level.program_id != program.id
            or period.status == "closed"
        ):
            raise HTTPException(
                422, "Section requires a compatible program, period and level"
            )
    elif resource == "section-groups":
        section = await scoped_reference(
            session, models.Section, institution_id, data["section_id"]
        )
        group = await scoped_reference(
            session, models.Group, institution_id, data["group_id"]
        )
        offering = await scoped_reference(
            session, models.Offering, institution_id, group.offering_id
        )
        subject = await scoped_reference(
            session, models.ProgramSubject, institution_id, offering.program_subject_id
        )
        period = await scoped_reference(
            session, models.Period, institution_id, section.period_id
        )
        if (
            section.status != "active"
            or group.status == "closed"
            or offering.status == "closed"
            or period.status == "closed"
            or offering.program_id != section.program_id
            or offering.period_id != section.period_id
            or subject.level_id not in (None, section.level_id)
        ):
            raise HTTPException(422, "Group is incompatible with the section")
    elif resource == "offerings":
        link = await scoped_reference(
            session, models.ProgramSubject, institution_id, data["program_subject_id"]
        )
        period = await scoped_reference(
            session, models.Period, institution_id, data["period_id"]
        )
        if link.program_id != period.program_id or period.status == "closed":
            raise HTTPException(422, "Incompatible program or closed period")
    elif resource == "groups":
        campus = await scoped_reference(
            session, models.Campus, institution_id, data["campus_id"]
        )
        offering = await scoped_reference(
            session, models.Offering, institution_id, data["offering_id"]
        )
        if campus.status != "active" or offering.status == "closed":
            raise HTTPException(422, "Campus unavailable or offering closed")
    elif resource == "teaching-assignments":
        group = await scoped_reference(
            session, models.Group, institution_id, data["group_id"]
        )
        if group.status == "closed":
            raise HTTPException(422, "Closed group cannot receive teachers")
        member = await scoped_reference(
            session, InstitutionMembership, institution_id, data["membership_id"]
        )
        if member.status != "active":
            raise HTTPException(422, "Teacher membership inactive")
        teacher_role = await session.scalar(
            select(Role.id).where(
                Role.scope_type == "institution", Role.name == "teacher"
            )
        )
        if (
            teacher_role is None
            or await session.get(InstitutionMembershipRole, (member.id, teacher_role))
            is None
        ):
            raise HTTPException(422, "Teacher role required")


async def create(
    session: AsyncSession,
    actor_id: uuid.UUID,
    institution_id: uuid.UUID,
    resource: str,
    data: dict,
):
    try:
        async with session.begin():
            await require_manager(session, actor_id, institution_id)
            await lock_configuration(session, institution_id)
            if (
                resource in ("periods", "offerings", "groups")
                and data.get("status") == "closed"
            ):
                raise HTTPException(409, "Use the academic closure workflow")
            await validate_relations(session, institution_id, resource, data)
            if resource == "offerings":
                link = await scoped_reference(
                    session,
                    models.ProgramSubject,
                    institution_id,
                    data["program_subject_id"],
                )
                data = {**data, "program_id": link.program_id}
            model = repository.RESOURCES[resource]
            item = None
            action = "created"
            if resource == "teaching-assignments":
                item = await session.scalar(
                    select(models.TeachingAssignment)
                    .where(
                        models.TeachingAssignment.institution_id == institution_id,
                        models.TeachingAssignment.group_id == data["group_id"],
                        models.TeachingAssignment.membership_id
                        == data["membership_id"],
                    )
                    .with_for_update()
                )
                if item and item.status == "active":
                    raise HTTPException(409, "Teacher already assigned")
                if item:
                    item.status = "active"
                    item.assigned_by = actor_id
                    action = "reactivated"
            if item is None:
                item = model(institution_id=institution_id, **data)
                if resource == "teaching-assignments":
                    item.assigned_by = actor_id
                session.add(item)
            await session.flush()
            if resource == "section-groups":
                from app.students.sections import sync_section_link

                assert isinstance(item, models.SectionGroup)
                await sync_section_link(
                    session, actor_id, institution_id, item, present=True
                )
            audit(
                session,
                actor_id,
                f"academic.{resource}.{action}",
                institution_id=institution_id,
                target_id=item.id,
            )
    except IntegrityError as exc:
        raise HTTPException(409, "Duplicate or referenced academic resource") from exc
    return item


async def update(
    session: AsyncSession,
    actor_id: uuid.UUID,
    institution_id: uuid.UUID,
    resource: str,
    item_id: uuid.UUID,
    data: dict,
):
    try:
        async with session.begin():
            await require_manager(session, actor_id, institution_id)
            await lock_configuration(session, institution_id)
            if (
                resource in ("periods", "offerings", "groups")
                and data.get("status") == "closed"
            ):
                raise HTTPException(409, "Use the academic closure workflow")
            item = await repository.scoped(
                session, repository.RESOURCES[resource], institution_id, item_id
            )
            if item is None:
                raise HTTPException(404, "Resource unavailable")
            if (
                resource in ("periods", "offerings", "groups")
                and item.status == "closed"
            ):
                raise HTTPException(409, "Closed resource is immutable")
            if resource == "programs" and item.organization_mode is not None:
                if data.get("organization_mode") is None:
                    data = {
                        **data,
                        "organization_mode": item.organization_mode,
                        "allow_direct_enrollment": item.allow_direct_enrollment,
                    }
                elif data["organization_mode"] != item.organization_mode:
                    raise HTTPException(
                        409, "Configured program organization cannot be changed"
                    )
            if resource == "sections" and any(
                data[key] != getattr(item, key)
                for key in ("program_id", "level_id", "period_id")
            ):
                raise HTTPException(
                    409, "Section program, level and period are immutable"
                )
            if resource == "sections" and data["status"] == "archived":
                await require_empty_section(session, institution_id, item.id)
            if resource == "section-groups" and (
                data["section_id"] != item.section_id
                or data["group_id"] != item.group_id
            ):
                raise HTTPException(
                    409, "Create a separate link to change its section or group"
                )
            if resource == "groups" and data["offering_id"] != item.offering_id:
                linked = await session.scalar(
                    select(models.SectionGroup.id)
                    .where(models.SectionGroup.group_id == item.id)
                    .limit(1)
                )
                if linked or await session.get(models.CatalogClassroom, item.id):
                    raise HTTPException(
                        409, "A linked classroom cannot change offering"
                    )
            if resource == "offerings" and (
                data["period_id"] != item.period_id
                or data["program_subject_id"] != item.program_subject_id
            ):
                linked = await session.scalar(
                    select(models.SectionGroup.id)
                    .join(models.Group, models.Group.id == models.SectionGroup.group_id)
                    .where(models.Group.offering_id == item.id)
                    .limit(1)
                )
                catalog_group = await session.scalar(
                    select(models.CatalogClassroom.group_id)
                    .join(
                        models.Group,
                        models.Group.id == models.CatalogClassroom.group_id,
                    )
                    .where(models.Group.offering_id == item.id)
                    .limit(1)
                )
                if linked or catalog_group:
                    raise HTTPException(
                        409, "A linked offering cannot change subject or period"
                    )
            if resource == "levels" and data["position"] != item.position:
                catalog_items = await session.scalars(
                    select(models.OrganizationAcademicItem)
                    .join(
                        models.Subject,
                        models.Subject.organization_item_id
                        == models.OrganizationAcademicItem.id,
                    )
                    .join(
                        models.ProgramSubject,
                        models.ProgramSubject.subject_id == models.Subject.id,
                    )
                    .where(
                        models.ProgramSubject.level_id == item.id,
                        models.OrganizationAcademicItem.cycle_code.is_not(None),
                    )
                    .distinct()
                )
                for catalog_item in catalog_items:
                    if not compatible_grade(
                        await catalog_grades(session, catalog_item), data["position"]
                    ):
                        raise HTTPException(
                            409,
                            "Level position would invalidate an adopted catalog item",
                        )
            await validate_relations(session, institution_id, resource, data)
            if resource == "offerings":
                link = await scoped_reference(
                    session,
                    models.ProgramSubject,
                    institution_id,
                    data["program_subject_id"],
                )
                data = {**data, "program_id": link.program_id}
            for key, value in data.items():
                setattr(item, key, value)
            await session.flush()
            if resource == "section-groups":
                from app.students.sections import sync_section_link

                await sync_section_link(
                    session, actor_id, institution_id, item, present=True
                )
            audit(
                session,
                actor_id,
                f"academic.{resource}.updated",
                institution_id=institution_id,
                target_id=item.id,
            )
    except IntegrityError as exc:
        raise HTTPException(409, "Duplicate or referenced academic resource") from exc
    return item


async def own_groups(
    session: AsyncSession, actor_id: uuid.UUID, institution_id: uuid.UUID
):
    await require_institution(session, actor_id, institution_id, "groups:read_own")
    query = (
        select(models.Group)
        .join(models.Offering, models.Offering.id == models.Group.offering_id)
        .join(models.Period, models.Period.id == models.Offering.period_id)
        .join(
            models.TeachingAssignment,
            models.TeachingAssignment.group_id == models.Group.id,
        )
        .join(
            InstitutionMembership,
            InstitutionMembership.id == models.TeachingAssignment.membership_id,
        )
        .where(
            models.Group.institution_id == institution_id,
            models.Period.status != "closed",
            InstitutionMembership.user_id == actor_id,
            InstitutionMembership.status == "active",
            models.TeachingAssignment.status == "active",
        )
    )
    return (await session.scalars(query)).all()


async def end_assignment(
    session: AsyncSession,
    actor_id: uuid.UUID,
    institution_id: uuid.UUID,
    assignment_id: uuid.UUID,
) -> models.TeachingAssignment:
    async with session.begin():
        await require_manager(session, actor_id, institution_id)
        item = await session.scalar(
            select(models.TeachingAssignment)
            .where(
                models.TeachingAssignment.id == assignment_id,
                models.TeachingAssignment.institution_id == institution_id,
            )
            .with_for_update()
        )
        if item is None:
            raise HTTPException(404, "Assignment unavailable")
        if item.status == "ended":
            raise HTTPException(409, "Assignment already ended")
        item.status = "ended"
        audit(
            session,
            actor_id,
            "academic.teaching-assignment.ended",
            institution_id=institution_id,
            target_id=item.id,
        )
    return item


async def delete(
    session: AsyncSession,
    actor_id: uuid.UUID,
    institution_id: uuid.UUID,
    resource: str,
    item_id: uuid.UUID,
) -> None:
    if resource == "teaching-assignments":
        raise HTTPException(405, "End the assignment instead")
    try:
        async with session.begin():
            await require_manager(session, actor_id, institution_id)
            await lock_configuration(session, institution_id)
            item = await session.scalar(
                select(repository.RESOURCES[resource])
                .where(
                    repository.RESOURCES[resource].id == item_id,
                    repository.RESOURCES[resource].institution_id == institution_id,
                )
                .with_for_update()
            )
            if item is None:
                raise HTTPException(404, "Resource unavailable")
            if (
                resource in ("periods", "offerings", "groups")
                and item.status == "closed"
            ):
                raise HTTPException(409, "Closed resource cannot be deleted")
            if resource == "section-groups":
                from app.students.sections import sync_section_link

                await sync_section_link(
                    session, actor_id, institution_id, item, present=False
                )
            await session.delete(item)
            await session.flush()
            audit(
                session,
                actor_id,
                f"academic.{resource}.deleted",
                institution_id=institution_id,
                target_id=item_id,
            )
    except IntegrityError as exc:
        raise HTTPException(409, "Resource has dependent records") from exc
