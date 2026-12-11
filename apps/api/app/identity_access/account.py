import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.service import require_manager
from app.classroom import storage
from app.core.database import get_session
from app.identity_access import models as identity
from app.identity_access.auth import CurrentUser, current_user
from app.students.models import (
    EnrollmentActivation,
    StudentCredential,
    StudentInstitutionRecord,
)
from app.tenancy.models import GoverningOrganization, Institution, MepTeacherOnboarding
from app.tenancy.repository import audit, ensure_profile

router = APIRouter(prefix="/api/v1", tags=["account"])
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]


async def bounded_file(request: Request, limit: int) -> bytes:
    payload = bytearray()
    async for chunk in request.stream():
        payload.extend(chunk)
        if len(payload) > limit:
            raise HTTPException(413, "File too large")
    return bytes(payload)


async def managed_profile(session, user_id):
    roles = (
        select(identity.InstitutionMembership.id)
        .join(identity.InstitutionMembershipRole)
        .join(identity.Role)
        .where(
            identity.InstitutionMembership.user_id == user_id,
            identity.InstitutionMembership.status == "active",
            identity.Role.scope_type == "institution",
            identity.Role.name.in_(("student", "guardian")),
        )
    )
    student = select(StudentInstitutionRecord.id).where(
        StudentInstitutionRecord.linked_user_id == user_id
    )
    admission = select(EnrollmentActivation.id).where(
        EnrollmentActivation.user_id == user_id
    )
    return bool(
        await session.scalar(
            select(roles.exists() | student.exists() | admission.exists())
        )
    )


@router.get("/me/profile")
async def profile(session: Session, user: User):
    account = await session.get(identity.Profile, user.id)
    registration = await session.scalar(
        select(EnrollmentActivation)
        .where(EnrollmentActivation.user_id == user.id)
        .order_by(EnrollmentActivation.birth_date.is_(None), EnrollmentActivation.id)
        .limit(1)
    )
    teacher_registration = await session.scalar(
        select(MepTeacherOnboarding)
        .where(MepTeacherOnboarding.user_id == user.id)
        .limit(1)
    )
    scopes = []
    for scope, member, link, entity, foreign_key in (
        (
            "institution",
            identity.InstitutionMembership,
            identity.InstitutionMembershipRole,
            Institution,
            identity.InstitutionMembership.institution_id,
        ),
        (
            "organization",
            identity.OrganizationMembership,
            identity.OrganizationMembershipRole,
            GoverningOrganization,
            identity.OrganizationMembership.organization_id,
        ),
    ):
        rows = await session.execute(
            select(entity.id, entity.name, entity.status, identity.Role.name)
            .select_from(member)
            .join(entity, entity.id == foreign_key)
            .join(link, link.membership_id == member.id)
            .join(identity.Role, identity.Role.id == link.role_id)
            .where(
                member.user_id == user.id,
                member.status == "active",
                identity.Role.scope_type == scope,
            )
            .order_by(entity.name, entity.id, identity.Role.name)
        )
        groups: dict[uuid.UUID, dict] = {}
        for entity_id, name, status, role in rows:
            groups.setdefault(
                entity_id,
                {
                    "id": entity_id,
                    "name": name,
                    "status": status,
                    "scope": scope,
                    "roles": [],
                },
            )["roles"].append(role)
        scopes.extend(groups.values())
    platform = (
        await session.scalars(
            select(identity.Role.name)
            .join(
                identity.PlatformMembershipRole,
                identity.PlatformMembershipRole.role_id == identity.Role.id,
            )
            .join(
                identity.PlatformMembership,
                identity.PlatformMembership.id
                == identity.PlatformMembershipRole.membership_id,
            )
            .where(
                identity.PlatformMembership.user_id == user.id,
                identity.PlatformMembership.status == "active",
                identity.Role.scope_type == "platform",
            )
            .order_by(identity.Role.name)
        )
    ).all()
    return {
        "name": (account.display_name if account else None)
        or (registration.name if registration else None)
        or (teacher_registration.full_name if teacher_registration else None),
        "email": user.email,
        "identity_number": registration.identity_number
        if registration
        else (
            teacher_registration.identity_normalized if teacher_registration else None
        ),
        "birth_date": registration.birth_date
        if registration
        else (teacher_registration.birth_date if teacher_registration else None),
        "has_avatar": bool(account and account.avatar_key),
        "can_edit_avatar": not await managed_profile(session, user.id),
        "scopes": scopes,
        "platform_roles": platform,
        "unassigned_roles": [teacher_registration.intended_role]
        if teacher_registration and teacher_registration.status == "activated"
        else [],
        "is_student": bool(
            await session.scalar(
                select(StudentInstitutionRecord.id)
                .where(StudentInstitutionRecord.linked_user_id == user.id)
                .limit(1)
            )
        ),
    }


@router.get("/me/profile/card")
async def profile_card(session: Session, user: User):
    account = await session.get(identity.Profile, user.id)
    return {
        "name": account.display_name if account else None,
        "has_avatar": bool(account and account.avatar_key),
    }


@router.get("/me/profile/avatar")
async def avatar(session: Session, user: User):
    account = await session.get(identity.Profile, user.id)
    if not account or not account.avatar_key:
        raise HTTPException(404, "Avatar unavailable")
    return {"url": await storage.signed_url(account.avatar_key)}


@router.put("/me/profile/avatar")
async def update_avatar(request: Request, session: Session, user: User):
    body = await bounded_file(request, 2 * 1024 * 1024)
    mime = storage.detect_type(body)
    if mime not in ("image/jpeg", "image/png"):
        raise HTTPException(415, "PNG or JPEG required")
    key = f"account-avatars/{user.id}/{uuid.uuid4()}"
    async with session.begin():
        if await managed_profile(session, user.id):
            raise HTTPException(403, "Institution administrator required")
        await ensure_profile(session, user.id, user.email)
        account = await session.get(identity.Profile, user.id)
        if account is None:
            raise HTTPException(404, "Profile unavailable")
        await storage.upload(key, body, mime)
        account.avatar_key = key
    return {"saved": True}


def credential_key(institution, credential):
    return f"{institution}/credentials/{credential}"


def own_credentials(user):
    student_ids = select(StudentInstitutionRecord.student_id).where(
        StudentInstitutionRecord.linked_user_id == user
    )
    return select(StudentCredential).where(
        StudentCredential.student_id.in_(student_ids)
    )


@router.get("/me/credentials")
async def credentials(session: Session, user: User):
    rows = await session.execute(
        own_credentials(user.id)
        .add_columns(Institution.name)
        .join(Institution, Institution.id == StudentCredential.institution_id)
        .order_by(StudentCredential.issued_on.desc(), StudentCredential.id)
    )
    return [
        {
            "id": item.id,
            "title": item.title,
            "kind": item.kind,
            "issued_on": item.issued_on,
            "institution": name,
        }
        for item, name in rows
    ]


@router.get("/me/credentials/{credential_id}/source")
async def credential_source(credential_id: uuid.UUID, session: Session, user: User):
    item = await session.scalar(
        own_credentials(user.id).where(StudentCredential.id == credential_id)
    )
    if item is None:
        raise HTTPException(404, "Document unavailable")
    return {
        "url": await storage.signed_url(credential_key(item.institution_id, item.id))
    }


@router.post(
    "/institutions/{institution_id}/students/{record_id}/credentials", status_code=201
)
async def issue_credential(
    institution_id: uuid.UUID,
    record_id: uuid.UUID,
    request: Request,
    session: Session,
    user: User,
    title: Annotated[str, Query(min_length=2, max_length=200)],
    kind: Literal["certificate", "diploma"],
    issued_on: date,
):
    title = title.strip()
    if len(title) < 2:
        raise HTTPException(422, "Title required")
    async with session.begin():
        await require_manager(session, user.id, institution_id)
        record = await session.get(StudentInstitutionRecord, record_id)
        if record is None or record.institution_id != institution_id:
            raise HTTPException(404, "Student unavailable")
        body = await bounded_file(request, 10 * 1024 * 1024)
        if storage.detect_type(body) != "application/pdf":
            raise HTTPException(415, "PDF required")
        item_id = uuid.uuid4()
        await storage.upload(
            credential_key(institution_id, item_id), body, "application/pdf"
        )
        session.add(
            StudentCredential(
                id=item_id,
                student_id=record.student_id,
                institution_id=institution_id,
                title=title,
                kind=kind,
                issued_on=issued_on,
            )
        )
        audit(
            session,
            user.id,
            "student.credential.issued",
            institution_id=institution_id,
            target_id=item_id,
        )
    return {"id": item_id}
