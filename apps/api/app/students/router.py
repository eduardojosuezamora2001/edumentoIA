import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.service import require_manager
from app.core.database import get_session
from app.identity_access.auth import CurrentUser, current_user
from app.students import (
    academic_record,
    academic_summary,
    conduct,
    group_transfers,
    models,
    repository,
    schemas,
    sections,
    service,
)
from app.students import (
    institution_transfers as transfers,
)

router = APIRouter(prefix="/api/v1/institutions/{institution_id}", tags=["students"])
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]


@router.get(
    "/classrooms/{group_id}/my-conduct", response_model=schemas.StudentConductOut
)
async def my_year_conduct(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    return await conduct.student_year_conduct(
        session, user.id, institution_id, group_id
    )


@router.get("/student-transfers", response_model=list[schemas.InstitutionTransferOut])
async def list_transfers(
    institution_id: uuid.UUID,
    session: Session,
    user: User,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await transfers.list_transfers(
        session, user.id, institution_id, offset=offset
    )


@router.get(
    "/student-transfers/destinations", response_model=list[schemas.TransferCenterOut]
)
async def transfer_destinations(
    institution_id: uuid.UUID,
    session: Session,
    user: User,
    search: Annotated[str, Query(max_length=100)] = "",
):
    return await transfers.destinations(
        session, user.id, institution_id, search.strip()
    )


@router.get("/student-transfers/location", response_model=schemas.TransferCenterOut)
async def read_transfer_location(institution_id: uuid.UUID, session: Session, user: User):
    return await transfers.read_location(session, user.id, institution_id)


@router.put("/student-transfers/location", response_model=schemas.TransferCenterOut)
async def update_transfer_location(
    institution_id: uuid.UUID,
    data: schemas.CenterLocationIn,
    session: Session,
    user: User,
):
    return await transfers.location(session, user.id, institution_id, data)


@router.get(
    "/student-transfers/sections", response_model=list[schemas.TransferSectionOut]
)
async def transfer_sections(institution_id: uuid.UUID, session: Session, user: User):
    return await transfers.available_sections(session, user.id, institution_id)


@router.get(
    "/student-transfers/guardians/{record_id}",
    response_model=list[schemas.TransferGuardianOut],
)
async def transfer_guardians(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    return await transfers.available_guardians(
        session, user.id, institution_id, record_id
    )


@router.post(
    "/student-transfers", response_model=schemas.InstitutionTransferOut, status_code=201
)
async def request_transfer(
    institution_id: uuid.UUID,
    data: schemas.TransferRequestIn,
    session: Session,
    user: User,
):
    return await transfers.request_transfer(session, user.id, institution_id, data)


@router.get(
    "/student-transfers/{transfer_id}/review", response_model=schemas.TransferReviewOut
)
async def review_transfer(
    institution_id: uuid.UUID, transfer_id: uuid.UUID, session: Session, user: User
):
    return await transfers.review(session, user.id, institution_id, transfer_id)


@router.post(
    "/student-transfers/{transfer_id}/decision",
    response_model=schemas.InstitutionTransferOut,
)
async def decide_transfer(
    institution_id: uuid.UUID,
    transfer_id: uuid.UUID,
    data: schemas.TransferDecisionIn,
    session: Session,
    user: User,
):
    return await transfers.decide(session, user.id, institution_id, transfer_id, data)


@router.post(
    "/student-transfers/{transfer_id}/cancel",
    response_model=schemas.InstitutionTransferOut,
)
async def cancel_transfer(
    institution_id: uuid.UUID, transfer_id: uuid.UUID, session: Session, user: User
):
    return await transfers.cancel(session, user.id, institution_id, transfer_id)


@router.get(
    "/guardians/me/transfers", response_model=list[schemas.InstitutionTransferOut]
)
async def guardian_transfers(
    institution_id: uuid.UUID,
    session: Session,
    user: User,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await transfers.list_transfers(
        session, user.id, institution_id, guardian=True, offset=offset
    )


@router.post(
    "/guardians/me/transfers/{transfer_id}/confirm",
    response_model=schemas.InstitutionTransferOut,
)
async def confirm_transfer(
    institution_id: uuid.UUID,
    transfer_id: uuid.UUID,
    data: schemas.TransferConfirmationIn,
    session: Session,
    user: User,
):
    return await transfers.confirm(
        session, user.id, institution_id, transfer_id, data.decided_at
    )


@router.get(
    "/guardians/me/students/{record_id}/record",
    response_model=schemas.AcademicRecordOut,
)
async def guardian_record(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    return await academic_record.linked_record(
        session, user.id, institution_id, record_id
    )


@router.get(
    "/guardians/me/students/{record_id}/activities/{activity_id}/review",
    response_model=schemas.GuardianActivityReviewOut,
)
async def guardian_activity_review(
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    activity_id: uuid.UUID,
    session: Session,
    user: User,
    attempt_number: int | None = None,
):
    return await academic_record.guardian_activity_review(
        session, user.id, institution_id, record_id, activity_id, attempt_number
    )


@router.get("/my/academic-history", response_model=list[schemas.AcademicRecordOut])
async def academic_history(institution_id: uuid.UUID, session: Session, user: User):
    return await academic_record.own_history(session, user.id, institution_id)


@router.get("/my/academic-summary", response_model=schemas.AcademicSummaryOut)
async def my_academic_summary(institution_id: uuid.UUID, session: Session, user: User):
    return await academic_summary.read_summary(session, user.id, institution_id)


@router.post("/my/academic-summary", response_model=schemas.AcademicSummaryOut)
async def request_academic_summary(
    institution_id: uuid.UUID,
    data: schemas.AcademicSummaryIn,
    session: Session,
    user: User,
):
    return await academic_summary.request_summary(
        session, user.id, institution_id, data.language
    )


@router.get(
    "/students/{record_id}/transfer-record", response_model=schemas.AcademicRecordOut
)
async def source_transfer_record(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    record = await conduct.scoped_record(session, user.id, institution_id, record_id)
    return await academic_record.details(session, record)


@router.get(
    "/students/{record_id}/academic-record", response_model=schemas.AcademicRecordOut
)
async def administrative_academic_record(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    record = await conduct.scoped_record(session, user.id, institution_id, record_id)
    return await academic_record.details(session, record)


@router.post(
    "/students/{record_id}/conduct-reports",
    response_model=schemas.ConductReportOut,
    status_code=201,
)
async def create_conduct_report(
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.ConductReportIn,
    session: Session,
    user: User,
    group_id: uuid.UUID | None = None,
):
    return await conduct.create_report(
        session, user.id, institution_id, record_id, data, group_id=group_id
    )


@router.get(
    "/students/{record_id}/conduct-reports",
    response_model=list[schemas.ConductReportOut],
)
async def list_conduct_reports(
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    session: Session,
    user: User,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await conduct.list_reports(
        session, user.id, institution_id, record_id, limit, offset
    )


@router.post("/students", response_model=schemas.StudentOut, status_code=201)
async def create_student(
    institution_id: uuid.UUID, data: schemas.StudentIn, session: Session, user: User
):
    return await service.create_student(session, user.id, institution_id, data)


@router.get("/students", response_model=list[schemas.StudentOut])
async def list_students(
    institution_id: uuid.UUID,
    session: Session,
    user: User,
    search: Annotated[str, Query(max_length=100)] = "",
    status: Literal["active", "inactive", "transferred"] | None = None,
    level_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    await require_manager(session, user.id, institution_id)
    query = select(models.StudentInstitutionRecord).where(
        models.StudentInstitutionRecord.institution_id == institution_id,
    )
    if search:
        query = query.where(repository.matches_student_name(search))
    if status is not None:
        query = query.where(models.StudentInstitutionRecord.status == status)
    if level_id is not None:
        query = query.where(repository.has_current_grade(institution_id, level_id))
    return (
        await session.scalars(
            query.order_by(
                models.StudentInstitutionRecord.display_name,
                models.StudentInstitutionRecord.id,
            )
            .limit(limit)
            .offset(offset)
        )
    ).all()


@router.get("/students/{record_id}", response_model=schemas.StudentOut)
async def read_student(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    await require_manager(session, user.id, institution_id)
    item = await repository.record(session, institution_id, record_id)
    if item is None:
        raise HTTPException(404, "Student unavailable")
    return item


@router.patch("/students/{record_id}", response_model=schemas.StudentOut)
async def update_student(
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.StudentUpdate,
    session: Session,
    user: User,
):
    return await service.update_student(
        session, user.id, institution_id, record_id, data
    )


@router.get(
    "/students/{record_id}/revisions", response_model=list[schemas.StudentRevisionOut]
)
async def student_revisions(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    await require_manager(session, user.id, institution_id)
    if await repository.record(session, institution_id, record_id) is None:
        raise HTTPException(404, "Student unavailable")
    return (
        await session.scalars(
            select(models.StudentRecordRevision)
            .where(
                models.StudentRecordRevision.institution_id == institution_id,
                models.StudentRecordRevision.record_id == record_id,
            )
            .order_by(models.StudentRecordRevision.changed_at)
        )
    ).all()


@router.post(
    "/students/{record_id}/enrollments",
    response_model=schemas.EnrollmentOut,
    status_code=201,
)
async def enroll(
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.EnrollmentIn,
    session: Session,
    user: User,
):
    return await service.enroll(session, user.id, institution_id, record_id, data)


@router.get(
    "/students/{record_id}/enrollments", response_model=list[schemas.EnrollmentOut]
)
async def enrollments(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    await require_manager(session, user.id, institution_id)
    if await repository.record(session, institution_id, record_id) is None:
        raise HTTPException(404, "Student unavailable")
    return (
        await session.scalars(
            select(models.Enrollment)
            .where(
                models.Enrollment.institution_id == institution_id,
                models.Enrollment.record_id == record_id,
            )
            .order_by(models.Enrollment.started_at.desc())
        )
    ).all()


@router.post(
    "/enrollments/{enrollment_id}/withdraw", response_model=schemas.EnrollmentOut
)
async def withdraw(
    institution_id: uuid.UUID, enrollment_id: uuid.UUID, session: Session, user: User
):
    return await service.withdraw(session, user.id, institution_id, enrollment_id)


@router.post(
    "/enrollments/{enrollment_id}/transfer/preview",
    response_model=schemas.SectionTransferPreview,
)
async def preview_group_transfer(
    institution_id: uuid.UUID,
    enrollment_id: uuid.UUID,
    data: schemas.GroupTransferIn,
    session: Session,
    user: User,
):
    return await group_transfers.preview(
        session, user.id, institution_id, enrollment_id, data
    )


@router.post(
    "/enrollments/{enrollment_id}/transfer", response_model=schemas.GroupTransferOut
)
async def confirm_group_transfer(
    institution_id: uuid.UUID,
    enrollment_id: uuid.UUID,
    data: schemas.GroupTransferIn,
    session: Session,
    user: User,
):
    return await group_transfers.confirm(
        session, user.id, institution_id, enrollment_id, data
    )


@router.get(
    "/students/{record_id}/sections", response_model=list[schemas.SectionMembershipOut]
)
async def student_sections(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    await require_manager(session, user.id, institution_id)
    if await repository.record(session, institution_id, record_id) is None:
        raise HTTPException(404, "Student unavailable")
    return (
        await session.scalars(
            select(models.SectionMembership)
            .where(
                models.SectionMembership.institution_id == institution_id,
                models.SectionMembership.record_id == record_id,
            )
            .order_by(models.SectionMembership.started_at.desc())
        )
    ).all()


@router.post(
    "/students/{record_id}/sections",
    response_model=schemas.SectionMembershipOut,
    status_code=201,
)
async def place_student(
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.SectionPlacementIn,
    session: Session,
    user: User,
):
    return await sections.place(session, user.id, institution_id, record_id, data)


@router.post(
    "/students/{record_id}/sections/transfer/preview",
    response_model=schemas.SectionTransferPreview,
)
async def preview_section_transfer(
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.SectionTransferIn,
    session: Session,
    user: User,
):
    return await sections.preview_transfer(
        session, user.id, institution_id, record_id, data
    )


@router.post(
    "/students/{record_id}/sections/transfer",
    response_model=schemas.SectionMembershipOut,
)
async def transfer_section(
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.SectionTransferIn,
    session: Session,
    user: User,
):
    return await sections.place(session, user.id, institution_id, record_id, data)


@router.post(
    "/students/{record_id}/guardians",
    response_model=schemas.GuardianLinkOut,
    status_code=201,
)
async def link_guardian(
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    data: schemas.GuardianLinkIn,
    session: Session,
    user: User,
):
    return await service.link_guardian(
        session, user.id, institution_id, record_id, data
    )


@router.get(
    "/students/{record_id}/guardians", response_model=list[schemas.GuardianLinkOut]
)
async def list_guardians(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    await require_manager(session, user.id, institution_id)
    if await repository.record(session, institution_id, record_id) is None:
        raise HTTPException(404, "Student unavailable")
    return (
        await session.scalars(
            select(models.GuardianLink)
            .where(
                models.GuardianLink.institution_id == institution_id,
                models.GuardianLink.record_id == record_id,
            )
            .order_by(models.GuardianLink.verified_at.desc())
        )
    ).all()


@router.put("/guardian-links/{link_id}", response_model=schemas.GuardianLinkOut)
async def update_guardian_link(
    institution_id: uuid.UUID,
    link_id: uuid.UUID,
    data: schemas.GuardianLinkUpdate,
    session: Session,
    user: User,
):
    return await service.update_guardian_link(
        session, user.id, institution_id, link_id, data
    )


@router.post("/guardian-links/{link_id}/revoke", response_model=schemas.GuardianLinkOut)
async def revoke_guardian_link(
    institution_id: uuid.UUID, link_id: uuid.UUID, session: Session, user: User
):
    return await service.revoke_guardian_link(session, user.id, institution_id, link_id)


@router.get("/guardians/me/students", response_model=list[schemas.LinkedStudentOut])
async def my_linked_students(institution_id: uuid.UUID, session: Session, user: User):
    await service.require_guardian_access(session, user.id, institution_id)
    rows = (
        await session.execute(
            select(models.GuardianLink, models.StudentInstitutionRecord.display_name)
            .join(
                models.StudentInstitutionRecord,
                models.StudentInstitutionRecord.id == models.GuardianLink.record_id,
            )
            .where(
                *repository.verified_guardian_links(institution_id, user.id),
                models.StudentInstitutionRecord.institution_id == institution_id,
            )
            .order_by(models.StudentInstitutionRecord.display_name)
        )
    ).all()
    return [
        schemas.LinkedStudentOut(
            record_id=link.record_id,
            display_name=name,
            relationship_type=link.relationship_type,
            can_view_attendance=link.can_view_attendance,
            can_view_grades=link.can_view_grades,
        )
        for link, name in rows
    ]


@router.get(
    "/guardians/me/students/{record_id}/attendance",
    response_model=list[schemas.LinkedAttendanceOut],
)
async def guardian_attendance(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    await service.require_guardian_link(
        session, user.id, institution_id, record_id, attendance=True
    )
    return await service.attendance_for_record(session, institution_id, record_id)


@router.get(
    "/guardians/me/students/{record_id}/grades",
    response_model=list[schemas.PublishedGradeOut],
)
async def guardian_grades(
    institution_id: uuid.UUID, record_id: uuid.UUID, session: Session, user: User
):
    await service.require_guardian_link(
        session, user.id, institution_id, record_id, grades=True
    )
    return await service.grades_for_record(session, institution_id, record_id)


@router.get("/my/attendance", response_model=list[schemas.LinkedAttendanceOut])
async def my_attendance(institution_id: uuid.UUID, session: Session, user: User):
    record = await service.own_student_record(session, user.id, institution_id)
    return await service.attendance_for_record(session, institution_id, record.id)


@router.get("/my/grades", response_model=list[schemas.PublishedGradeOut])
async def my_grades(institution_id: uuid.UUID, session: Session, user: User):
    record = await service.own_student_record(session, user.id, institution_id)
    return await service.grades_for_record(session, institution_id, record.id)
