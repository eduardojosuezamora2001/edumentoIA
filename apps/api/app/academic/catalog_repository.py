import uuid

from sqlalchemy import exists, func, select

from app.academic import models as a
from app.academic.catalog_policy import item_grades
from app.documents_rag import models as d
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    Role,
)
from app.tenancy.models import GoverningOrganization, Institution


def published_sources(organization_id):
    return (
        select(d.Version, d.Document.title)
        .select_from(d.Version)
        .join(d.Document, d.Version.document_id == d.Document.id)
        .join(Institution, d.Document.institution_id == Institution.id)
        .join(
            GoverningOrganization,
            GoverningOrganization.id == Institution.governing_organization_id,
        )
        .where(
            Institution.governing_organization_id == organization_id,
            GoverningOrganization.status == "active",
            d.Document.scope == "official",
            d.Version.status == "published",
        )
    )


def organization_items(organization_id):
    item = a.OrganizationAcademicItem
    return select(item).where(item.organization_id == organization_id)


async def catalog_grades(session, item: a.OrganizationAcademicItem) -> tuple[int, ...]:
    if item.cycle_code is None:
        return ()
    organization = await session.get(GoverningOrganization, item.organization_id)
    return item_grades(
        organization.organization_type, item.cycle_code, item.grade_position
    )


def teaching_options(institution_id):
    link = a.ProgramSubject
    return (
        select(
            link.id,
            link.program_id,
            link.level_id,
            a.Subject.name,
            a.Program.name,
            a.Level.name,
        )
        .select_from(link)
        .join(a.Subject, a.Subject.id == link.subject_id)
        .join(a.Program, a.Program.id == link.program_id)
        .outerjoin(a.Level, a.Level.id == link.level_id)
        .join(
            a.OrganizationAcademicItem,
            a.OrganizationAcademicItem.id == a.Subject.organization_item_id,
        )
        .join(Institution, Institution.id == link.institution_id)
        .where(
            link.institution_id == institution_id,
            a.Subject.status == "active",
            a.Program.status != "archived",
            a.OrganizationAcademicItem.organization_id
            == Institution.governing_organization_id,
        )
        .order_by(a.Subject.name, a.Program.name, a.Level.position, link.id)
    )


def teacher_options(institution_id):
    member = InstitutionMembership
    return (
        select(member.id, Profile.display_name, Profile.email)
        .select_from(member)
        .join(Profile, Profile.id == member.user_id)
        .join(
            InstitutionMembershipRole,
            InstitutionMembershipRole.membership_id == member.id,
        )
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .where(
            member.institution_id == institution_id,
            member.status == "active",
            Role.scope_type == "institution",
            Role.name == "teacher",
        )
        .order_by(Profile.display_name, Profile.email, member.id)
    )


async def reusable_classrooms(session, offering_id, code, section_id):
    group, link = a.Group, a.SectionGroup
    linked = exists().where(link.group_id == group.id)
    target = (
        (group.code == code)
        if section_id is None
        else (
            exists().where(
                link.group_id == group.id, link.section_id == section_id, link.required
            )
            & ~exists().where(link.group_id == group.id, link.section_id != section_id)
        )
        | ((group.code == code) & ~linked)
    )
    if section_id is None:
        target = target & ~linked
    return (
        await session.scalars(
            select(group).where(group.offering_id == offering_id, target).limit(2)
        )
    ).all()


async def catalog_reference(session, item_id: uuid.UUID, level_position: int):
    return await session.get(a.OrganizationAcademicReference, (item_id, level_position))


def regulation_versions(item_id):
    regulation = a.CatalogRegulation
    return select(regulation).where(regulation.item_id == item_id)


def regulation_context(institution_id):
    link = a.ProgramSubject
    item = a.OrganizationAcademicItem
    return (
        select(
            item,
            func.coalesce(a.Level.position, 0),
            GoverningOrganization.organization_type,
        )
        .select_from(link)
        .join(a.Subject, a.Subject.id == link.subject_id)
        .join(item, item.id == a.Subject.organization_item_id)
        .join(Institution, Institution.id == link.institution_id)
        .join(GoverningOrganization, GoverningOrganization.id == item.organization_id)
        .outerjoin(a.Level, a.Level.id == link.level_id)
        .where(
            link.institution_id == institution_id,
            Institution.governing_organization_id == item.organization_id,
            GoverningOrganization.status == "active",
        )
    )
