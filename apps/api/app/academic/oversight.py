import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import Select, func, null, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic import models, schedule
from app.attendance.models import AttendanceEntry, ClassSession
from app.classroom.models import Activity
from app.core.database import get_session
from app.core.search import contains_ignoring_accents
from app.gradebook.models import GradeEntry, GradeItem
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    OrganizationMembership,
    OrganizationMembershipRole,
    Profile,
    Role,
)
from app.students.models import Enrollment, StudentInstitutionRecord
from app.tenancy.models import GoverningOrganization, Institution
from app.tenancy.territorial_models import TerritorialGrant
from app.tenancy.territorial_policy import (
    ACADEMIC_DIRECTORY,
    academic_directory_grants,
    live_grant,
    territorial_authority_access,
)

router = APIRouter(prefix="/organizations/{organization_id}/academic-oversight")
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]
Search = Annotated[str, Query(max_length=100)]
Offset = Annotated[int, Query(ge=0, le=10000)]
Limit = Annotated[int, Query(ge=1, le=101)]
PAGE_SIZE = 30


class DirectoryEntry(BaseModel):
    id: uuid.UUID
    name: str


class StudentEntry(DirectoryEntry):
    center: str


class ClassroomEntry(DirectoryEntry):
    code: str


class ClassroomAssignment(ClassroomEntry):
    institution_id: uuid.UUID
    center: str
    status: str
    started_at: datetime
    ended_at: datetime | None = None


class StudentAttendance(BaseModel):
    group_id: uuid.UUID
    occurs_on: date
    label: str
    status: str


class StudentGrade(BaseModel):
    group_id: uuid.UUID
    title: str
    points: Decimal
    max_points: Decimal


class StudentDetail(StudentEntry):
    institution_id: uuid.UUID
    status: str
    created_at: datetime
    classrooms: list[ClassroomAssignment]
    attendance: list[StudentAttendance]
    grades: list[StudentGrade]


class StaffEntry(DirectoryEntry):
    email: str | None


class StaffRole(BaseModel):
    institution_id: uuid.UUID | None = None
    center: str
    role: str
    status: str


class StaffDetail(StaffEntry):
    roles: list[StaffRole]
    classrooms: list[ClassroomAssignment]


def contains(column, search: str):
    return contains_ignoring_accents(column, search)


async def authorized_centers(
    session: AsyncSession, actor: uuid.UUID, organization: uuid.UUID
):
    grant = academic_directory_grants(actor, organization)
    if not await session.scalar(grant.limit(1)):
        raise HTTPException(403, "Academic oversight permission required")
    return select(Institution.id).where(
        Institution.governing_organization_id == organization,
        Institution.status == "active",
        territorial_authority_access(actor, ACADEMIC_DIRECTORY),
    )


async def directory_page(
    session: AsyncSession, response: Response, query: Select, offset: int, limit: int
):
    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )
    response.headers["X-Total-Count"] = str(total or 0)
    result = await session.execute(query.limit(limit).offset(offset))
    return result.mappings().all()


@router.get("/centers", response_model=list[DirectoryEntry])
async def centers(
    organization_id: uuid.UUID,
    session: Session,
    user: User,
    response: Response,
    search: Search = "",
    offset: Offset = 0,
    limit: Limit = PAGE_SIZE,
):
    allowed = await authorized_centers(session, user.id, organization_id)
    query = (
        select(Institution.id, Institution.name)
        .where(Institution.id.in_(allowed), contains(Institution.name, search))
        .order_by(Institution.name, Institution.id)
    )
    return await directory_page(session, response, query, offset, limit)


@router.get("/students", response_model=list[StudentEntry])
async def students(
    organization_id: uuid.UUID,
    session: Session,
    user: User,
    response: Response,
    search: Search = "",
    offset: Offset = 0,
    institution_id: uuid.UUID | None = None,
    group_id: uuid.UUID | None = None,
    limit: Limit = PAGE_SIZE,
):
    allowed = await authorized_centers(session, user.id, organization_id)
    if len(search.strip()) < 2 and institution_id is None and group_id is None:
        response.headers["X-Total-Count"] = "0"
        return []
    record = StudentInstitutionRecord
    filters = []
    if institution_id is not None:
        filters.append(record.institution_id == institution_id)
    if group_id is not None:
        filters.append(
            select(Enrollment.id)
            .where(
                Enrollment.record_id == record.id,
                Enrollment.institution_id == record.institution_id,
                Enrollment.group_id == group_id,
                Enrollment.status == "active",
            )
            .exists()
        )
    query = (
        select(
            record.id,
            record.display_name.label("name"),
            Institution.name.label("center"),
        )
        .join(Institution, Institution.id == record.institution_id)
        .where(
            record.institution_id.in_(allowed),
            contains(record.display_name, search),
            *filters,
        )
        .order_by(record.display_name, record.id)
    )
    return await directory_page(session, response, query, offset, limit)


async def require_center(
    session: AsyncSession,
    actor: uuid.UUID,
    organization: uuid.UUID,
    institution: uuid.UUID,
):
    allowed = await authorized_centers(session, actor, organization)
    if await session.scalar(allowed.where(Institution.id == institution)) is None:
        raise HTTPException(404, "Center unavailable")


@router.get("/centers/{institution_id}/classrooms", response_model=list[ClassroomEntry])
async def classrooms(
    organization_id: uuid.UUID,
    institution_id: uuid.UUID,
    session: Session,
    user: User,
    response: Response,
    search: Search = "",
    offset: Offset = 0,
    limit: Limit = PAGE_SIZE,
):
    await require_center(session, user.id, organization_id, institution_id)
    group = models.Group
    subject = models.Subject
    query = (
        select(group.id, subject.name, group.code)
        .join(models.Offering, models.Offering.id == group.offering_id)
        .join(
            models.ProgramSubject,
            models.ProgramSubject.id == models.Offering.program_subject_id,
        )
        .join(subject, subject.id == models.ProgramSubject.subject_id)
        .where(
            group.institution_id == institution_id,
            group.status == "active",
            or_(contains(group.code, search), contains(subject.name, search)),
        )
        .order_by(group.code, group.id)
    )
    return await directory_page(session, response, query, offset, limit)


@router.get("/centers/{institution_id}/schedule", response_model=schedule.ScheduleOut)
async def weekly_schedule(
    organization_id: uuid.UUID,
    institution_id: uuid.UUID,
    session: Session,
    user: User,
):
    await require_center(session, user.id, organization_id, institution_id)
    return await schedule.timetable(session, institution_id, include_email=False)


def classroom_assignments(relation, started_at):
    group = models.Group
    return (
        select(
            group.id,
            models.Subject.name,
            group.code,
            group.institution_id,
            Institution.name.label("center"),
            relation.status,
            started_at.label("started_at"),
        )
        .select_from(relation)
        .join(
            group,
            (group.id == relation.group_id)
            & (group.institution_id == relation.institution_id),
        )
        .join(Institution, Institution.id == group.institution_id)
        .join(models.Offering, models.Offering.id == group.offering_id)
        .join(
            models.ProgramSubject,
            models.ProgramSubject.id == models.Offering.program_subject_id,
        )
        .join(models.Subject, models.Subject.id == models.ProgramSubject.subject_id)
        .order_by(started_at.desc(), group.id)
    )


@router.get("/students/{record_id}", response_model=StudentDetail)
async def student_detail(
    organization_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    allowed = await authorized_centers(session, user.id, organization_id)
    record = StudentInstitutionRecord
    result = await session.execute(
        select(
            record.id,
            record.display_name.label("name"),
            Institution.name.label("center"),
            record.institution_id,
            record.status,
            record.created_at,
        )
        .join(Institution, Institution.id == record.institution_id)
        .where(record.id == record_id, record.institution_id.in_(allowed))
    )
    student = result.mappings().one_or_none()
    if student is None:
        raise HTTPException(404, "Student unavailable")
    enrollments = select(Enrollment.id).where(
        Enrollment.record_id == record_id,
        Enrollment.institution_id == student["institution_id"],
    )
    rooms = await session.execute(
        classroom_assignments(Enrollment, Enrollment.started_at)
        .add_columns(Enrollment.ended_at)
        .where(Enrollment.id.in_(enrollments))
    )
    attendance = await session.execute(
        select(
            AttendanceEntry.group_id,
            ClassSession.occurs_on,
            ClassSession.label,
            AttendanceEntry.status,
        )
        .join(ClassSession, ClassSession.id == AttendanceEntry.session_id)
        .where(AttendanceEntry.enrollment_id.in_(enrollments))
        .order_by(ClassSession.occurs_on.desc(), AttendanceEntry.id)
    )
    grades = await session.execute(
        select(
            GradeEntry.group_id,
            func.coalesce(Activity.content["title"].as_string(), "—").label("title"),
            GradeEntry.points,
            GradeItem.max_points,
        )
        .join(GradeItem, GradeItem.id == GradeEntry.item_id)
        .join(Activity, Activity.id == GradeItem.activity_id)
        .where(
            GradeEntry.enrollment_id.in_(enrollments), GradeEntry.status == "published"
        )
        .order_by(GradeEntry.recorded_at.desc(), GradeEntry.id)
    )
    return {
        **student,
        "classrooms": rooms.mappings().all(),
        "attendance": attendance.mappings().all(),
        "grades": grades.mappings().all(),
    }


async def staff_scope(
    session: AsyncSession, actor: uuid.UUID, organization: uuid.UUID, kind: str
):
    allowed = await authorized_centers(session, actor, organization)
    member = InstitutionMembership
    roles = (
        (Role.name == "teacher")
        if kind == "teachers"
        else Role.name.not_in(("student", "guardian"))
    )
    institutional = (
        select(
            member.user_id,
            member.institution_id,
            Institution.name.label("center"),
            Role.name.label("role"),
            member.status,
        )
        .join(
            InstitutionMembershipRole,
            InstitutionMembershipRole.membership_id == member.id,
        )
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .join(Institution, Institution.id == member.institution_id)
        .where(
            member.institution_id.in_(allowed),
            member.status == "active",
            Role.scope_type == "institution",
            roles,
        )
    )
    if kind == "teachers":
        return institutional.subquery()
    central = (
        academic_directory_grants(actor, organization)
        .where(TerritorialGrant.profile == "mep_central")
        .correlate(None)
        .exists()
    )
    org_member = OrganizationMembership
    organization_roles = (
        select(
            org_member.user_id,
            null().label("institution_id"),
            GoverningOrganization.name.label("center"),
            Role.name.label("role"),
            org_member.status,
        )
        .join(
            GoverningOrganization,
            GoverningOrganization.id == org_member.organization_id,
        )
        .join(
            OrganizationMembershipRole,
            OrganizationMembershipRole.membership_id == org_member.id,
        )
        .join(Role, Role.id == OrganizationMembershipRole.role_id)
        .where(
            org_member.organization_id == organization,
            org_member.status == "active",
            org_member.verified_at.is_not(None),
            Role.scope_type == "organization",
            central,
        )
    )
    delegates = (
        select(
            org_member.user_id,
            null().label("institution_id"),
            GoverningOrganization.name.label("center"),
            TerritorialGrant.profile.label("role"),
            org_member.status,
        )
        .join(
            GoverningOrganization,
            GoverningOrganization.id == org_member.organization_id,
        )
        .join(TerritorialGrant, TerritorialGrant.membership_id == org_member.id)
        .where(
            org_member.organization_id == organization,
            org_member.status == "active",
            org_member.verified_at.is_not(None),
            live_grant(),
            central,
        )
    )
    return institutional.union(organization_roles, delegates).subquery()


StaffKind = Literal["teachers", "employees"]


@router.get("/staff/{kind}", response_model=list[StaffEntry])
async def staff(
    organization_id: uuid.UUID,
    kind: StaffKind,
    session: Session,
    user: User,
    response: Response,
    search: Search = "",
    category: Literal["teacher", "director"] | None = None,
    institution_id: uuid.UUID | None = None,
    offset: Offset = 0,
    limit: Limit = PAGE_SIZE,
):
    scope = await staff_scope(session, user.id, organization_id, kind)
    members = select(scope.c.user_id)
    if category is not None:
        members = members.where(scope.c.role == category)
    if institution_id is not None:
        members = members.where(scope.c.institution_id == institution_id)
    name = func.coalesce(Profile.display_name, Profile.email, "—")
    query = (
        select(Profile.id, name.label("name"), Profile.email)
        .where(
            Profile.id.in_(members),
            or_(contains(name, search), contains(Profile.email, search)),
        )
        .order_by(name, Profile.id)
    )
    return await directory_page(session, response, query, offset, limit)


@router.get("/staff/{kind}/{profile_id}", response_model=StaffDetail)
async def staff_detail(
    organization_id: uuid.UUID,
    kind: StaffKind,
    profile_id: uuid.UUID,
    session: Session,
    user: User,
):
    scope = await staff_scope(session, user.id, organization_id, kind)
    roles = (
        (
            await session.execute(
                select(scope)
                .where(scope.c.user_id == profile_id)
                .order_by(scope.c.center, scope.c.role)
            )
        )
        .mappings()
        .all()
    )
    if not roles:
        raise HTTPException(404, "Staff member unavailable")
    profile = await session.get(Profile, profile_id)
    if profile is None:
        raise HTTPException(404, "Staff member unavailable")
    allowed = await authorized_centers(session, user.id, organization_id)
    assignment = models.TeachingAssignment
    rooms = await session.execute(
        classroom_assignments(assignment, assignment.created_at)
        .join(
            InstitutionMembership, InstitutionMembership.id == assignment.membership_id
        )
        .where(
            InstitutionMembership.user_id == profile_id,
            InstitutionMembership.status == "active",
            assignment.institution_id.in_(allowed),
        )
    )
    return {
        "id": profile.id,
        "name": profile.display_name or profile.email or "—",
        "email": profile.email,
        "roles": roles,
        "classrooms": rooms.mappings().all(),
    }
