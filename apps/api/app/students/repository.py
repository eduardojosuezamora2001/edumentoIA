import uuid
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import Group, Offering, Period, ProgramSubject, Section
from app.core.search import contains_ignoring_accents
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Role,
)
from app.students.models import (
    ConductReport,
    Enrollment,
    GuardianLink,
    SectionMembership,
    StudentInstitutionRecord,
)


def matches_student_name(search: str):
    return contains_ignoring_accents(StudentInstitutionRecord.display_name, search)


def has_current_grade(institution_id: uuid.UUID, level_id: uuid.UUID):
    section = (
        select(SectionMembership.id)
        .join(Section, Section.id == SectionMembership.section_id)
        .join(Period, Period.id == SectionMembership.period_id)
        .where(
            SectionMembership.record_id == StudentInstitutionRecord.id,
            SectionMembership.institution_id == institution_id,
            SectionMembership.ended_at.is_(None),
            Section.level_id == level_id,
            Period.status == "active",
        )
        .exists()
    )
    group = (
        select(Enrollment.id)
        .join(Group, Group.id == Enrollment.group_id)
        .join(Offering, Offering.id == Group.offering_id)
        .join(Period, Period.id == Offering.period_id)
        .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
        .where(
            Enrollment.record_id == StudentInstitutionRecord.id,
            Enrollment.institution_id == institution_id,
            Enrollment.status == "active",
            Period.status == "active",
            ProgramSubject.level_id == level_id,
        )
        .exists()
    )
    return or_(section, group)


async def record(
    session: AsyncSession,
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    *,
    lock=False,
):
    query = select(StudentInstitutionRecord).where(
        StudentInstitutionRecord.id == record_id,
        StudentInstitutionRecord.institution_id == institution_id,
    )
    return await session.scalar(query.with_for_update() if lock else query)


async def active_enrollment(
    session: AsyncSession,
    institution_id: uuid.UUID,
    user_id: uuid.UUID,
    group_id: uuid.UUID,
) -> bool:
    return (
        await session.scalar(
            select(Enrollment.id)
            .join(
                StudentInstitutionRecord,
                StudentInstitutionRecord.id == Enrollment.record_id,
            )
            .join(
                InstitutionMembership,
                InstitutionMembership.user_id
                == StudentInstitutionRecord.linked_user_id,
            )
            .join(
                InstitutionMembershipRole,
                InstitutionMembershipRole.membership_id == InstitutionMembership.id,
            )
            .join(Role, Role.id == InstitutionMembershipRole.role_id)
            .where(
                Enrollment.institution_id == institution_id,
                Enrollment.group_id == group_id,
                Enrollment.status == "active",
                StudentInstitutionRecord.linked_user_id == user_id,
                StudentInstitutionRecord.institution_id == institution_id,
                StudentInstitutionRecord.status == "active",
                InstitutionMembership.institution_id == institution_id,
                InstitutionMembership.status == "active",
                Role.scope_type == "institution",
                Role.name == "student",
            )
        )
        is not None
    )


async def student_member(
    session: AsyncSession, institution_id: uuid.UUID, user_id: uuid.UUID
) -> InstitutionMembership | None:
    return await session.scalar(
        select(InstitutionMembership)
        .join(
            InstitutionMembershipRole,
            InstitutionMembershipRole.membership_id == InstitutionMembership.id,
        )
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .where(
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.user_id == user_id,
            InstitutionMembership.status == "active",
            Role.scope_type == "institution",
            Role.name == "student",
        )
    )


async def guardian_member(
    session: AsyncSession, institution_id: uuid.UUID, user_id: uuid.UUID
) -> InstitutionMembership | None:
    return await session.scalar(
        select(InstitutionMembership)
        .join(
            InstitutionMembershipRole,
            InstitutionMembershipRole.membership_id == InstitutionMembership.id,
        )
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .where(
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.user_id == user_id,
            InstitutionMembership.status == "active",
            Role.scope_type == "institution",
            Role.name == "guardian",
        )
    )


async def guardian_link(
    session: AsyncSession,
    institution_id: uuid.UUID,
    link_id: uuid.UUID,
    *,
    lock: bool = False,
) -> GuardianLink | None:
    query = select(GuardianLink).where(
        GuardianLink.id == link_id,
        GuardianLink.institution_id == institution_id,
    )
    return await session.scalar(query.with_for_update() if lock else query)


def verified_guardian_links(institution_id: uuid.UUID, guardian_id: uuid.UUID):
    return (
        GuardianLink.institution_id == institution_id,
        GuardianLink.guardian_user_id == guardian_id,
        GuardianLink.status == "active",
        GuardianLink.verified_at.is_not(None),
        GuardianLink.verified_by != GuardianLink.guardian_user_id,
    )


async def conduct_reports(
    session: AsyncSession,
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    limit: int | None,
    offset: int,
    *,
    occurred_between: tuple[datetime, datetime] | None = None,
):
    query = select(ConductReport).where(
        ConductReport.institution_id == institution_id,
        ConductReport.record_id == record_id,
    )
    if occurred_between is not None:
        start, end = occurred_between
        query = query.where(
            ConductReport.occurred_at >= start, ConductReport.occurred_at < end
        )
    return (
        await session.scalars(
            query.order_by(ConductReport.created_at.desc(), ConductReport.id.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()


async def student_conduct_scope(
    session: AsyncSession, institution: uuid.UUID, group: uuid.UUID, actor: uuid.UUID
):
    return (
        await session.execute(
            select(Enrollment.record_id, Period.starts_on)
            .join(
                StudentInstitutionRecord,
                StudentInstitutionRecord.id == Enrollment.record_id,
            )
            .join(Group, Group.id == Enrollment.group_id)
            .join(Offering, Offering.id == Group.offering_id)
            .join(Period, Period.id == Offering.period_id)
            .where(
                Enrollment.institution_id == institution,
                Enrollment.group_id == group,
                Enrollment.status == "active",
                StudentInstitutionRecord.institution_id == institution,
                StudentInstitutionRecord.linked_user_id == actor,
                StudentInstitutionRecord.status == "active",
                Group.institution_id == institution,
                Offering.institution_id == institution,
                Period.institution_id == institution,
            )
        )
    ).first()
