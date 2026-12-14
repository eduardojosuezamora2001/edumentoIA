import uuid

from fastapi import APIRouter
from sqlalchemy import select

from app.academic.models import (
    Group,
    Level,
    Offering,
    Period,
    ProgramSubject,
    Subject,
    TeachingAssignment,
)
from app.classroom import models as m
from app.classroom import schemas as s
from app.classroom import service
from app.classroom.policies import group_access
from app.classroom.routes.dependencies import Session, User
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Role,
    RolePermission,
)
from app.students.models import Enrollment, StudentInstitutionRecord

router = APIRouter()


@router.get("/classrooms")
async def classrooms(institution_id: uuid.UUID, session: Session, user: User):
    member_ids = select(InstitutionMembership.id).where(
        InstitutionMembership.institution_id == institution_id,
        InstitutionMembership.user_id == user.id,
        InstitutionMembership.status == "active",
    )
    enrolled_groups = (
        select(Enrollment.group_id)
        .join(
            StudentInstitutionRecord,
            StudentInstitutionRecord.id == Enrollment.record_id,
        )
        .join(
            InstitutionMembership,
            InstitutionMembership.user_id == StudentInstitutionRecord.linked_user_id,
        )
        .join(
            InstitutionMembershipRole,
            InstitutionMembershipRole.membership_id == InstitutionMembership.id,
        )
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .where(
            Enrollment.institution_id == institution_id,
            Enrollment.status == "active",
            StudentInstitutionRecord.institution_id == institution_id,
            StudentInstitutionRecord.status == "active",
            StudentInstitutionRecord.linked_user_id == user.id,
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.status == "active",
            Role.scope_type == "institution",
            Role.name == "student",
        )
    )
    learner_groups = select(m.Participant.group_id).where(
        m.Participant.membership_id.in_(member_ids),
        m.Participant.status == "active",
        m.Participant.group_id.in_(enrolled_groups),
    )
    teaching_members = (
        select(InstitutionMembershipRole.membership_id)
        .join(
            RolePermission, RolePermission.role_id == InstitutionMembershipRole.role_id
        )
        .where(
            InstitutionMembershipRole.membership_id.in_(member_ids),
            RolePermission.permission == "classroom:teach",
        )
    )
    teacher_groups = select(TeachingAssignment.group_id).where(
        TeachingAssignment.membership_id.in_(teaching_members),
        TeachingAssignment.status == "active",
    )
    academic_manager = (
        select(InstitutionMembershipRole.membership_id)
        .join(Role, Role.id == InstitutionMembershipRole.role_id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .where(
            InstitutionMembershipRole.membership_id.in_(member_ids),
            Role.scope_type == "institution",
            RolePermission.permission == "academic:manage",
        )
        .exists()
    )
    from app.tenancy.models import Institution

    rows = (
        await session.execute(
            select(
                Group,
                Subject.name,
                Subject.id,
                Group.id.in_(teacher_groups),
                Level.id,
                Level.name,
            )
            .join(Institution, Institution.id == Group.institution_id)
            .join(Offering, Offering.id == Group.offering_id)
            .join(Period, Period.id == Offering.period_id)
            .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
            .join(Subject, Subject.id == ProgramSubject.subject_id)
            .outerjoin(Level, Level.id == ProgramSubject.level_id)
            .where(
                Institution.status == "active",
                Group.institution_id == institution_id,
                Period.status != "closed",
                Group.id.in_(learner_groups)
                | Group.id.in_(teacher_groups)
                | (academic_manager & (Group.status == "active")),
            )
            .order_by(Group.code)
        )
    ).all()
    return [
        {
            "id": row.id,
            "code": row.code,
            "status": row.status,
            "subject_name": subject,
            "subject_id": subject_id,
            "teacher": teacher,
            "level_id": level_id,
            "level_name": level_name,
        }
        for row, subject, subject_id, teacher, level_id, level_name in rows
    ]


@router.get("/classrooms/{group_id}/access")
async def access(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    from app.core.config import get_settings

    teacher = await group_access(session, user.id, institution_id, group_id)
    code, subject_name, subject_id = (
        await session.execute(
            select(Group.code, Subject.name, Subject.id)
            .join(Offering, Offering.id == Group.offering_id)
            .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
            .join(Subject, Subject.id == ProgramSubject.subject_id)
            .where(Group.id == group_id, Group.institution_id == institution_id)
        )
    ).one()
    return {
        "teacher": teacher,
        "code": code,
        "subject_name": subject_name,
        "subject_id": subject_id,
        "ai_available": bool(
            get_settings().ai_api_url and get_settings().ai_chat_model
        ),
        "storage_available": bool(get_settings().supabase_storage_secret_key),
    }


@router.put("/classrooms/{group_id}/participants", response_model=s.EntityOut)
async def participant(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    data: s.ParticipantIn,
    session: Session,
    user: User,
):
    return await service.participant(session, user.id, institution_id, group_id, data)
