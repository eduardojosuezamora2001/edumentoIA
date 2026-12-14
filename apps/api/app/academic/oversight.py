import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import Select, and_, case, func, literal, null, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic import models, schedule
from app.attendance.models import AttendanceEntry, ClassSession
from app.classroom.models import Activity
from app.core.database import get_session
from app.core.search import contains_ignoring_accents
from app.gradebook.models import GradeEntry, GradeItem
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.models import (
    DirectorAssignment,
    InstitutionMembership,
    InstitutionMembershipRole,
    OrganizationMembership,
    OrganizationMembershipRole,
    Profile,
    Role,
)
from app.students.models import Enrollment, SectionMembership, StudentInstitutionRecord
from app.tenancy.models import GoverningOrganization, Institution, MepTeacherOnboarding
from app.tenancy.repository import audit
from app.tenancy.schemas import EntityOut
from app.tenancy.services.staff_mobility import StaffMobilityIn, change_assignment
from app.tenancy.services.teacher_classifications import (
    TeacherAreasIn,
    TeacherClassificationRecord,
    TeacherClassificationsIn,
)
from app.tenancy.staff_access import CENTRAL_ADMIN_PERMISSION
from app.tenancy.territorial_models import TerritorialGrant
from app.tenancy.territorial_policy import (
    ACADEMIC_DIRECTORY,
    academic_directory_grants,
    grants_query,
    live_grant,
    require_central,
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
    current_sections: list[str]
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


class StaffHistoryEntry(StaffRole):
    started_at: datetime | None
    ended_at: datetime | None


class StaffDetail(StaffEntry):
    can_manage_assignments: bool = False
    history: list[StaffHistoryEntry]
    roles: list[StaffRole]
    classrooms: list[ClassroomAssignment]


class TeacherAccountEntry(BaseModel):
    id: uuid.UUID
    profile_id: uuid.UUID | None
    name: str
    login_email: str | None
    role: str
    activation_status: Literal[
        "pending_email", "email_sent", "email_failed", "activated"
    ]
    institution_id: uuid.UUID | None
    institution_name: str | None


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


class CenterDetail(DirectoryEntry):
    can_manage_catalog: bool = False
    institution_type: str
    official_code: str | None
    province: str | None
    canton: str | None
    district: str | None
    map_coordinates: str | None


@router.get("/centers/{institution_id}", response_model=CenterDetail)
async def center_detail(
    organization_id: uuid.UUID, institution_id: uuid.UUID, session: Session, user: User
):
    allowed = await authorized_centers(session, user.id, organization_id)
    result = await session.execute(
        select(
            Institution.id,
            Institution.name,
            Institution.institution_type,
            Institution.official_code,
            Institution.province,
            Institution.canton,
            Institution.district,
            Institution.map_coordinates,
        ).where(Institution.id == institution_id, Institution.id.in_(allowed))
    )
    center = result.mappings().one_or_none()
    if center is None:
        raise HTTPException(404, "Center unavailable")
    can_manage_catalog = (
        await session.scalar(
            grants_query(user.id, CENTRAL_ADMIN_PERMISSION)
            .where(
                TerritorialGrant.organization_id == organization_id,
                TerritorialGrant.profile == "mep_central",
            )
            .limit(1)
        )
        is not None
    )
    return {**center, "can_manage_catalog": can_manage_catalog}


@router.get("/centers/{institution_id}/sections", response_model=list[ClassroomEntry])
async def center_sections(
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
    section = models.Section
    query = (
        select(section.id, section.name, section.code)
        .where(
            section.institution_id == institution_id,
            or_(contains(section.name, search), contains(section.code, search)),
        )
        .order_by(section.name, section.id)
    )
    return await directory_page(session, response, query, offset, limit)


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
    sections = await session.scalars(
        select(models.Section.name)
        .join_from(
            SectionMembership,
            models.Section,
            models.Section.id == SectionMembership.section_id,
        )
        .where(
            SectionMembership.record_id == record_id,
            SectionMembership.institution_id == student["institution_id"],
            SectionMembership.ended_at.is_(None),
            models.Section.institution_id == student["institution_id"],
            models.Section.status == "active",
        )
        .distinct()
        .order_by(models.Section.name)
    )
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
        "current_sections": sections.all(),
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
    unassigned_teachers = (
        select(
            MepTeacherOnboarding.user_id,
            null().label("institution_id"),
            GoverningOrganization.name.label("center"),
            literal("teacher").label("role"),
            literal("unassigned").label("status"),
        )
        .join(
            GoverningOrganization,
            GoverningOrganization.id == MepTeacherOnboarding.organization_id,
        )
        .where(
            MepTeacherOnboarding.organization_id == organization,
            MepTeacherOnboarding.status == "activated",
            MepTeacherOnboarding.user_id.is_not(None),
            MepTeacherOnboarding.institution_id.is_(None),
            or_(central, MepTeacherOnboarding.created_by == actor),
        )
    )
    return institutional.union(
        organization_roles, delegates, unassigned_teachers
    ).subquery()


StaffKind = Literal["teachers", "employees"]


@router.get("/staff/{kind}", response_model=list[StaffEntry])
async def staff(
    organization_id: uuid.UUID,
    kind: StaffKind,
    session: Session,
    user: User,
    response: Response,
    search: Search = "",
    category: Literal["teacher", "director", "administrative"] | None = None,
    institution_id: uuid.UUID | None = None,
    offset: Offset = 0,
    limit: Limit = PAGE_SIZE,
):
    scope = await staff_scope(session, user.id, organization_id, kind)
    members = select(scope.c.user_id)
    if category == "administrative":
        members = members.where(
            scope.c.institution_id.is_not(None), scope.c.role != "teacher"
        )
    elif category is not None:
        members = members.where(scope.c.role == category)
    if institution_id is not None:
        members = members.where(scope.c.institution_id == institution_id)
    if kind == "employees":
        onboarding_teacher = (
            select(MepTeacherOnboarding.id)
            .where(
                MepTeacherOnboarding.user_id == scope.c.user_id,
                MepTeacherOnboarding.organization_id == organization_id,
            )
            .exists()
        )
        members = members.where(~and_(scope.c.role == "teacher", onboarding_teacher))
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


@router.get("/teacher-accounts", response_model=list[TeacherAccountEntry])
async def teacher_accounts(
    organization_id: uuid.UUID,
    session: Session,
    user: User,
    response: Response,
    search: Search = "",
    activation_status: Literal["activated", "pending", "email_failed"] | None = None,
    assignment_status: Literal["assigned", "unassigned"] | None = None,
    institution_id: uuid.UUID | None = None,
    category: Literal["teacher", "director", "administrative"] | None = None,
    offset: Offset = 0,
    limit: Limit = PAGE_SIZE,
):
    await authorized_centers(session, user.id, organization_id)
    allowed = select(Institution.id).where(
        Institution.governing_organization_id == organization_id,
        Institution.status.in_(("active", "pending_setup")),
        territorial_authority_access(user.id, ACADEMIC_DIRECTORY),
    )
    central = (
        academic_directory_grants(user.id, organization_id)
        .where(TerritorialGrant.profile == "mep_central")
        .correlate(None)
        .exists()
    )
    visible_to_actor = or_(
        central,
        MepTeacherOnboarding.created_by == user.id,
        MepTeacherOnboarding.institution_id.in_(allowed),
    )
    query = (
        select(
            MepTeacherOnboarding.id,
            MepTeacherOnboarding.user_id.label("profile_id"),
            MepTeacherOnboarding.full_name.label("name"),
            MepTeacherOnboarding.login_email,
            MepTeacherOnboarding.intended_role.label("role"),
            MepTeacherOnboarding.status.label("activation_status"),
            MepTeacherOnboarding.institution_id,
            Institution.name.label("institution_name"),
        )
        .outerjoin(Institution, Institution.id == MepTeacherOnboarding.institution_id)
        .where(
            MepTeacherOnboarding.organization_id == organization_id,
            visible_to_actor,
        )
    )
    visible_onboardings = query.subquery()
    scope = await staff_scope(session, user.id, organization_id, "employees")
    existing = (
        select(
            Profile.id,
            Profile.id.label("profile_id"),
            func.coalesce(Profile.display_name, Profile.email, "?").label("name"),
            Profile.email.label("login_email"),
            scope.c.role,
            literal("activated").label("activation_status"),
            scope.c.institution_id,
            scope.c.center.label("institution_name"),
        )
        .join(scope, scope.c.user_id == Profile.id)
        .where(
            or_(
                ~select(visible_onboardings.c.id)
                .where(
                    visible_onboardings.c.profile_id == Profile.id,
                    visible_onboardings.c.role == scope.c.role,
                    visible_onboardings.c.institution_id.is_not_distinct_from(
                        scope.c.institution_id
                    ),
                )
                .exists(),
            )
        )
    )
    rows = query.union(existing).subquery()
    query = select(rows)
    if category == "administrative":
        query = query.where(
            rows.c.institution_id.is_not(None), rows.c.role != "teacher"
        )
    elif category:
        query = query.where(rows.c.role == category)
    if activation_status == "activated":
        query = query.where(rows.c.activation_status == "activated")
    elif activation_status == "pending":
        query = query.where(
            rows.c.activation_status.in_(
                ("pending_email", "email_sent", "email_failed")
            )
        )
    elif activation_status == "email_failed":
        query = query.where(rows.c.activation_status == "email_failed")
    if assignment_status == "assigned":
        query = query.where(rows.c.institution_id.is_not(None))
    elif assignment_status == "unassigned":
        query = query.where(rows.c.institution_id.is_(None))
    if institution_id is not None:
        query = query.where(rows.c.institution_id == institution_id)
    query = query.where(
        or_(
            contains(rows.c.name, search),
            contains(rows.c.login_email, search),
        )
    )
    person_id = func.coalesce(rows.c.profile_id, rows.c.id)
    people = (
        query.distinct(person_id)
        .order_by(
            person_id,
            (rows.c.profile_id == rows.c.id).asc(),
            rows.c.id,
            rows.c.role,
            rows.c.institution_id,
        )
        .subquery()
    )
    page = select(people).order_by(people.c.name, people.c.id)
    return await directory_page(session, response, page, offset, limit)


@router.post("/staff/employees/{profile_id}/assignments", response_model=EntityOut)
async def assign_employee(
    organization_id: uuid.UUID,
    profile_id: uuid.UUID,
    data: StaffMobilityIn,
    session: Session,
    user: User,
):
    return await change_assignment(session, user, organization_id, profile_id, data)


async def require_classification_access(
    session: Session, user: User, organization_id: uuid.UUID, profile_id: uuid.UUID
):
    if profile_id == user.id:
        raise HTTPException(403, "Self classification is forbidden")
    await require_central(session, user.id, organization_id, CENTRAL_ADMIN_PERMISSION)
    scope = await staff_scope(session, user.id, organization_id, "employees")
    if (
        await session.scalar(
            select(scope.c.user_id)
            .where(scope.c.user_id == profile_id, scope.c.role == "teacher")
            .limit(1)
        )
        is None
    ):
        raise HTTPException(404, "Teacher unavailable")


@router.get(
    "/staff/employees/{profile_id}/classifications",
    response_model=TeacherClassificationsIn,
)
async def teacher_classifications(
    organization_id: uuid.UUID, profile_id: uuid.UUID, session: Session, user: User
):
    await require_classification_access(session, user, organization_id, profile_id)
    record = await session.get(
        TeacherClassificationRecord, (organization_id, profile_id)
    )
    return {"items": record.items if record else []}


@router.put(
    "/staff/employees/{profile_id}/classifications",
    response_model=TeacherClassificationsIn,
)
async def update_teacher_classifications(
    organization_id: uuid.UUID,
    profile_id: uuid.UUID,
    data: TeacherClassificationsIn,
    session: Session,
    user: User,
):
    async with session.begin():
        await require_classification_access(session, user, organization_id, profile_id)
        await session.get(Profile, profile_id, with_for_update=True)
        record = await session.get(
            TeacherClassificationRecord, (organization_id, profile_id)
        )
        items = [item.model_dump() for item in data.items]
        if record is None:
            session.add(
                TeacherClassificationRecord(
                    organization_id=organization_id, profile_id=profile_id, items=items
                )
            )
        else:
            record.items = items
        audit(
            session,
            user.id,
            "mep.teacher_classifications_updated",
            organization_id=organization_id,
            target_id=profile_id,
        )
    return data


@router.get("/staff/employees/{profile_id}/areas", response_model=TeacherAreasIn)
async def teacher_areas(
    organization_id: uuid.UUID,
    profile_id: uuid.UUID,
    session: Session,
    user: User,
):
    await require_classification_access(session, user, organization_id, profile_id)
    record = await session.get(
        TeacherClassificationRecord, (organization_id, profile_id)
    )
    return {"items": record.areas if record else []}


@router.put("/staff/employees/{profile_id}/areas", response_model=TeacherAreasIn)
async def update_teacher_areas(
    organization_id: uuid.UUID,
    profile_id: uuid.UUID,
    data: TeacherAreasIn,
    session: Session,
    user: User,
):
    async with session.begin():
        await require_classification_access(session, user, organization_id, profile_id)
        await session.get(Profile, profile_id, with_for_update=True)
        record = await session.get(
            TeacherClassificationRecord, (organization_id, profile_id)
        )
        if record is None:
            session.add(
                TeacherClassificationRecord(
                    organization_id=organization_id,
                    profile_id=profile_id,
                    items=[],
                    areas=data.items,
                )
            )
        else:
            record.areas = data.items
        audit(
            session,
            user.id,
            "mep.teacher_areas_updated",
            organization_id=organization_id,
            target_id=profile_id,
        )
    return data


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
    member = InstitutionMembership
    memberships = (
        select(
            member.institution_id,
            Institution.name.label("center"),
            Role.name.label("role"),
            member.status,
            null().label("started_at"),
            null().label("ended_at"),
        )
        .join(Institution, Institution.id == member.institution_id)
        .join(
            InstitutionMembershipRole,
            InstitutionMembershipRole.membership_id == member.id,
        )
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .where(
            member.user_id == profile_id,
            member.institution_id.in_(allowed),
            member.status != "invited",
            Role.scope_type == "institution",
            Role.name.not_in(("student", "guardian", "director")),
        )
    )
    directorships = (
        select(
            DirectorAssignment.institution_id,
            Institution.name.label("center"),
            literal("director").label("role"),
            case(
                (DirectorAssignment.ends_at.is_not(None), "ended"),
                else_=member.status,
            ).label("status"),
            DirectorAssignment.starts_at.label("started_at"),
            DirectorAssignment.ends_at.label("ended_at"),
        )
        .join(member, member.id == DirectorAssignment.membership_id)
        .join(Institution, Institution.id == DirectorAssignment.institution_id)
        .where(
            member.user_id == profile_id,
            DirectorAssignment.institution_id.in_(allowed),
        )
    )
    history = memberships.union_all(directorships).subquery()
    history_query = select(history)
    if kind == "teachers":
        history_query = history_query.where(history.c.role == "teacher")
    history_rows = await session.execute(
        history_query.order_by(
            history.c.started_at.desc().nulls_last(), history.c.center, history.c.role
        )
    )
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
        "history": history_rows.mappings().all(),
        "can_manage_assignments": profile_id != user.id
        and (
            await session.scalar(
                grants_query(user.id, CENTRAL_ADMIN_PERMISSION)
                .where(
                    TerritorialGrant.organization_id == organization_id,
                    TerritorialGrant.profile == "mep_central",
                )
                .limit(1)
            )
        )
        is not None,
        "classrooms": rooms.mappings().all(),
    }
