"""Temporary MEP account registration and direct institution assignment for teachers."""

import asyncio
import hmac
import html
import re
import smtplib
import ssl
import unicodedata
import uuid
from datetime import date, timedelta, timezone
from email.message import EmailMessage
from typing import Annotated, Literal, cast

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.browser import browser_origin
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    Role,
    now_utc,
)
from app.tenancy.models import (
    AuditEvent,
    GoverningOrganization,
    Institution,
    MepTeacherOnboarding,
)
from app.tenancy.schemas import DirectorIn
from app.tenancy.services.directors import request_director_in_transaction
from app.tenancy.services.staff_eligibility import require_single_administrative_center
from app.tenancy.staff_access import CENTRAL_ADMIN_PERMISSION
from app.tenancy.territorial_models import TerritorialGrant
from app.tenancy.territorial_policy import (
    grants_query,
    require_central,
    require_institution_authority,
)

router = APIRouter(prefix="/api/v1", tags=["mep-teacher-onboarding"])
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]
Identity = Annotated[
    str,
    Field(min_length=4, max_length=40, pattern=r"^[a-zA-Z0-9]+(?:[ -][a-zA-Z0-9]+)*$"),
]
FullName = Annotated[str, Field(min_length=2, max_length=160)]
Email = Annotated[
    str,
    StringConstraints(
        min_length=3,
        max_length=254,
        pattern=r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$",
    ),
]
OnboardingStatus = Literal["pending_email", "email_sent", "email_failed"]
EmailDeliveryStatus = Literal["sent", "failed", "unconfigured"]
TEACHER_ONBOARDING_PERMISSION = "mep:manage_teacher_onboarding"


class MepTeacherOnboardingIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    full_name: FullName
    identity_number: Identity
    birth_date: date
    personal_email: Email

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        if any(ord(char) < 32 for char in value):
            raise ValueError("Invalid name")
        return value

    @field_validator("identity_number")
    @classmethod
    def normalize_identity(cls, value: str) -> str:
        return re.sub(r"[ -]", "", value).upper()

    @field_validator("personal_email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("birth_date")
    @classmethod
    def require_adult(cls, value: date) -> date:
        costa_rica_today = now_utc().astimezone(timezone(timedelta(hours=-6))).date()
        age = (
            costa_rica_today.year
            - value.year
            - (
                (costa_rica_today.month, costa_rica_today.day)
                < (value.month, value.day)
            )
        )
        if age < 18 or value >= costa_rica_today:
            raise ValueError("Teacher must be an adult")
        return value


class MepTeacherOnboardingOut(BaseModel):
    id: uuid.UUID
    role: Literal["teacher"] = "teacher"
    login_email: str
    status: OnboardingStatus
    email_status: EmailDeliveryStatus


def email_status_for(
    item: MepTeacherOnboarding, status: EmailDeliveryStatus
) -> MepTeacherOnboardingOut:
    return MepTeacherOnboardingOut(
        id=item.id,
        login_email=item.login_email,
        status=cast(OnboardingStatus, item.status),
        email_status=status,
    )


class MepTeacherActivationIn(BaseModel):
    token: str = Field(pattern=r"^[0-9a-f]{32}\.[0-9a-f]{64}$")
    password: str = Field(min_length=12, max_length=72)
    privacy_accepted: Literal[True]


class MepTeacherActivationTokenIn(BaseModel):
    token: str = Field(pattern=r"^[0-9a-f]{32}\.[0-9a-f]{64}$")


class MepTeacherInstitutionAssignmentIn(BaseModel):
    institution_id: uuid.UUID
    role: Literal["teacher", "administrator", "director"] = "teacher"


class MepTeacherInstitutionAssignmentOut(BaseModel):
    onboarding_id: uuid.UUID
    institution_id: uuid.UUID
    assigned: Literal[True] = True


class MepTeacherActivationNameOut(BaseModel):
    name: str
    login_email: str


def identity_key(value: str) -> str:
    return re.sub(r"[ -]", "", value).upper()


def teacher_login_base(full_name: str) -> str:
    normalized = (
        unicodedata.normalize("NFKD", full_name)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    parts = re.findall(r"[a-z0-9]+", normalized)
    if not parts:
        return "docente"
    first_name = parts[0][:24]
    surname = parts[-1][:24] if len(parts) > 1 else "docente"
    return f"{first_name}.{surname}"


def teacher_login_candidate(base: str, ordinal: int) -> str:
    suffix = "" if ordinal == 1 else f".{ordinal}"
    return f"{base}{suffix}@mep.go.cr"


async def next_teacher_login_email(session: AsyncSession, full_name: str) -> str:
    base = teacher_login_base(full_name)
    # Serialize all MEP login allocation so simultaneous registrations cannot
    # select the same available candidate before either one is committed.
    await session.execute(
        text(
            "SELECT pg_advisory_xact_lock("
            "hashtextextended('mep_teacher_login_allocator', 0))"
        )
    )
    for ordinal in range(1, 100_001):
        candidate = teacher_login_candidate(base, ordinal)
        is_taken = await session.scalar(
            text(
                "SELECT EXISTS ("
                "SELECT 1 FROM auth.users WHERE lower(email) = :email"
                ") OR EXISTS ("
                "SELECT 1 FROM public.mep_teacher_onboardings "
                "WHERE lower(login_email) = :email"
                ")"
            ),
            {"email": candidate},
        )
        if not is_taken:
            return candidate
    raise HTTPException(409, "Unable to allocate a unique MEP login")


async def require_teacher_onboarding_scope(
    session: AsyncSession, user_id: uuid.UUID, organization_id: uuid.UUID
) -> None:
    allowed = await session.scalar(
        grants_query(user_id, TEACHER_ONBOARDING_PERMISSION).where(
            TerritorialGrant.organization_id == organization_id,
            TerritorialGrant.profile.in_(("mep_central", "mep_regional")),
        )
    )
    if allowed is None:
        raise HTTPException(403, "Teacher onboarding permission required")


async def activate_teacher_membership(
    session: AsyncSession,
    item: MepTeacherOnboarding,
    user_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> None:
    if item.institution_id is None or item.intended_role == "director":
        return
    institution = await session.scalar(
        select(Institution).where(
            Institution.id == item.institution_id,
            Institution.governing_organization_id == item.organization_id,
            Institution.status.in_(("active", "pending_setup")),
        )
    )
    if institution is None:
        raise HTTPException(409, "Assigned institution is unavailable")
    if item.intended_role == "administrator":
        await require_single_administrative_center(session, user_id, institution.id)
    membership = await session.scalar(
        select(InstitutionMembership)
        .where(
            InstitutionMembership.institution_id == institution.id,
            InstitutionMembership.user_id == user_id,
        )
        .with_for_update()
    )
    if membership is None:
        membership = InstitutionMembership(
            institution_id=institution.id, user_id=user_id, status="active"
        )
        session.add(membership)
        await session.flush()
    elif membership.status != "active":
        raise HTTPException(409, "Teacher membership is not active")
    teacher_role = await session.scalar(
        select(Role).where(
            Role.scope_type == "institution", Role.name == item.intended_role
        )
    )
    if teacher_role is None:
        raise HTTPException(503, "Teacher role is unavailable")
    existing_role = await session.get(
        InstitutionMembershipRole, (membership.id, teacher_role.id)
    )
    if existing_role is None:
        session.add(
            InstitutionMembershipRole(
                membership_id=membership.id,
                role_id=teacher_role.id,
                granted_by=item.institution_assigned_by or actor_id,
            )
        )


def activation_settings():
    settings = get_settings()
    secret = settings.enrollment_activation_secret
    if (
        not secret
        or len(secret.get_secret_value()) < 32
        or not settings.enrollment_activation_origin
        or settings.enrollment_activation_origin not in settings.cors_origins
        or not settings.enrollment_smtp_host
        or not settings.enrollment_email_from
        or not settings.supabase_url
        or not settings.supabase_storage_secret_key
        or bool(settings.enrollment_smtp_username)
        != bool(settings.enrollment_smtp_password)
    ):
        return None
    return settings


def activation_token(item: MepTeacherOnboarding, secret: str) -> str:
    expires = int(item.expires_at.timestamp())
    value = f"mep-teacher:v1:{item.id.hex}:{expires}"
    signature = hmac.digest(secret.encode(), value.encode(), "sha256").hex()
    return f"{item.id.hex}.{signature}"


def send_activation_email(
    settings, recipient: str, item: MepTeacherOnboarding, token: str
):
    activation_url = f"{settings.enrollment_activation_origin}/activate#{token}"
    message = EmailMessage()
    message["From"] = settings.enrollment_email_from
    message["To"] = recipient
    message["Subject"] = "EduMentor AI: activa tu cuenta docente del MEP"
    message.set_content(
        "Se cre\u00f3 tu cuenta docente temporal del MEP.\n\n"
        f"Usuario para iniciar sesi\u00f3n: {item.login_email}\n\n"
        "Abr\u00ed este enlace para activar la cuenta y crear tu contrase\u00f1a. "
        "El enlace se puede usar una sola vez y vence en 48 horas:\n"
        f"{activation_url}\n\n"
        "El correo @mep.go.cr es tu usuario de acceso a EduMentor; "
        "este mensaje se envi\u00f3 a tu correo personal y no crea un buz\u00f3n de correo.\n\n"
        "La DRE asignar\u00e1 tu cuenta a una instituci\u00f3n sin una invitaci\u00f3n. "
        "Luego, la administraci\u00f3n institucional te asignar\u00e1 las aulas."
    )
    login_email = html.escape(item.login_email)
    safe_activation_url = html.escape(activation_url, quote=True)
    message.add_alternative(
        f"""<!doctype html>
<html lang="es"><body style="margin:0;background:#f3f6f4;font-family:Arial,sans-serif;color:#18332d">
  <main style="max-width:560px;margin:32px auto;padding:28px;background:#fff;border:1px solid #d5e0da;border-radius:12px">
    <h1 style="font-size:22px;margin:0 0 16px">Activa tu cuenta docente del MEP</h1>
    <p>Se cre\u00f3 tu cuenta temporal para acceder a EduMentor.</p>
    <p>Tu usuario para iniciar sesi\u00f3n es:<br><strong>{login_email}</strong></p>
    <p>Us\u00e1 el siguiente enlace para activar la cuenta y crear tu contrase\u00f1a. Deber\u00e1s crearla antes de iniciar sesi\u00f3n.</p>
    <p style="margin:24px 0"><a href="{safe_activation_url}" style="display:inline-block;padding:12px 18px;background:#176451;color:#fff;text-decoration:none;border-radius:8px;font-weight:bold">Activar cuenta y crear contrase\u00f1a</a></p>
    <p>El enlace es de un solo uso y vence en 48 horas.</p>
    <p>El correo <strong>@mep.go.cr</strong> es tu usuario de acceso a EduMentor; este mensaje se envi\u00f3 a tu correo personal y no crea un buz\u00f3n.</p>
    <p>La DRE asignar\u00e1 tu cuenta a una instituci\u00f3n sin una invitaci\u00f3n. Luego, la administraci\u00f3n institucional te asignar\u00e1 las aulas.</p>
  </main>
</body></html>""",
        subtype="html",
    )
    with smtplib.SMTP_SSL(
        settings.enrollment_smtp_host,
        settings.enrollment_smtp_port,
        timeout=10,
        context=ssl.create_default_context(),
    ) as smtp:
        if settings.enrollment_smtp_username and settings.enrollment_smtp_password:
            smtp.login(
                settings.enrollment_smtp_username,
                settings.enrollment_smtp_password.get_secret_value(),
            )
        smtp.send_message(message)


async def send_provisioning_email(
    item: MepTeacherOnboarding,
) -> EmailDeliveryStatus:
    settings = activation_settings()
    if settings is None or settings.enrollment_activation_secret is None:
        return "unconfigured"
    token = activation_token(
        item, settings.enrollment_activation_secret.get_secret_value()
    )
    try:
        await asyncio.to_thread(
            send_activation_email, settings, item.personal_email, item, token
        )
    except (OSError, smtplib.SMTPException, ValueError):
        return "failed"
    return "sent"


def valid_token(item: MepTeacherOnboarding, token: str, secret: str) -> bool:
    return (
        item.user_id is None
        and item.expires_at > now_utc()
        and hmac.compare_digest(token, activation_token(item, secret))
    )


async def provision_auth_user(
    session: AsyncSession, item: MepTeacherOnboarding, password: str
) -> uuid.UUID:
    settings = get_settings()
    secret = settings.supabase_storage_secret_key
    if not settings.supabase_url or not secret:
        raise HTTPException(503, "Authentication unavailable")
    existing = await session.execute(
        text(
            "SELECT id, raw_app_meta_data ->> 'mep_teacher_activation' AS activation "
            "FROM auth.users WHERE lower(email) = :email AND deleted_at IS NULL"
        ),
        {"email": item.login_email.lower()},
    )
    account = existing.mappings().one_or_none()
    if account and account["activation"] != item.id.hex:
        raise HTTPException(409, "Login email unavailable")
    key = secret.get_secret_value()
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    url = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users"
    payload = {
        "email": item.login_email,
        "password": password,
        "email_confirm": True,
        "app_metadata": {"mep_teacher_activation": item.id.hex},
    }
    try:
        async with httpx.AsyncClient(timeout=8, headers=headers) as client:
            if account:
                response = await client.put(f"{url}/{account['id']}", json=payload)
            else:
                response = await client.post(url, json=payload)
        if response.status_code in (400, 422):
            raise HTTPException(422, "Password or account rejected")
        if response.status_code == 429:
            raise HTTPException(429, "Try again later")
        response.raise_for_status()
        return uuid.UUID(response.json()["id"])
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise HTTPException(503, "Authentication unavailable") from exc


@router.post(
    "/organizations/{organization_id}/temporary-teachers",
    response_model=MepTeacherOnboardingOut,
    status_code=201,
)
async def create_temporary_teacher(
    organization_id: uuid.UUID,
    data: MepTeacherOnboardingIn,
    session: Session,
    user: User,
):
    async with session.begin():
        await require_teacher_onboarding_scope(session, user.id, organization_id)
        organization = await session.scalar(
            select(GoverningOrganization).where(
                GoverningOrganization.id == organization_id,
                GoverningOrganization.organization_type == "MEP",
                GoverningOrganization.status == "active",
            )
        )
        if organization is None:
            raise HTTPException(404, "MEP organization unavailable")
        item_id = uuid.uuid4()
        login_email = await next_teacher_login_email(session, data.full_name)
        item = MepTeacherOnboarding(
            id=item_id,
            organization_id=organization_id,
            created_by=user.id,
            full_name=data.full_name,
            identity_normalized=identity_key(data.identity_number),
            birth_date=data.birth_date,
            personal_email=str(data.personal_email),
            login_email=login_email,
            status="pending_email",
            expires_at=now_utc() + timedelta(hours=48),
            last_email_attempt_at=now_utc(),
        )
        session.add(item)
        session.add(
            AuditEvent(
                actor_id=user.id,
                organization_id=organization_id,
                action="mep.teacher_onboarding_created",
                target_id=item_id,
                reason="Temporary MEP/DRE registration; institutional assignment pending",
            )
        )
        try:
            await session.flush()
        except IntegrityError as exc:
            raise HTTPException(
                409, "Identity already registered in this organization"
            ) from exc

    email_status = await send_provisioning_email(item)
    async with session.begin():
        await session.refresh(item, with_for_update=True)
        item.status = (
            "email_sent"
            if email_status == "sent"
            else ("email_failed" if email_status == "failed" else "pending_email")
        )
    return email_status_for(item, email_status)


@router.post(
    "/organizations/{organization_id}/temporary-teachers/{onboarding_id}/resend",
    response_model=MepTeacherOnboardingOut,
)
async def resend_temporary_teacher_activation(
    organization_id: uuid.UUID,
    onboarding_id: uuid.UUID,
    session: Session,
    user: User,
):
    async with session.begin():
        await require_teacher_onboarding_scope(session, user.id, organization_id)
        item = await session.scalar(
            select(MepTeacherOnboarding)
            .where(
                MepTeacherOnboarding.id == onboarding_id,
                MepTeacherOnboarding.organization_id == organization_id,
                MepTeacherOnboarding.user_id.is_(None),
            )
            .with_for_update()
        )
        if item is None:
            raise HTTPException(404, "Pending onboarding unavailable")
        now = now_utc()
        if item.last_email_attempt_at and now - item.last_email_attempt_at < timedelta(
            seconds=30
        ):
            raise HTTPException(429, "Wait before resending activation email")
        item.last_email_attempt_at = now
        if item.expires_at <= now:
            item.expires_at = now + timedelta(hours=48)
        item.status = "pending_email"
        session.add(
            AuditEvent(
                actor_id=user.id,
                organization_id=organization_id,
                action="mep.teacher_onboarding_activation_resent",
                target_id=item.id,
            )
        )
    email_status = await send_provisioning_email(item)
    async with session.begin():
        await session.refresh(item, with_for_update=True)
        item.status = (
            "email_sent"
            if email_status == "sent"
            else ("email_failed" if email_status == "failed" else "pending_email")
        )
    return email_status_for(item, email_status)


@router.post(
    "/organizations/{organization_id}/temporary-teachers/{onboarding_id}/institution",
    response_model=MepTeacherInstitutionAssignmentOut,
)
async def assign_temporary_teacher_institution(
    organization_id: uuid.UUID,
    onboarding_id: uuid.UUID,
    data: MepTeacherInstitutionAssignmentIn,
    session: Session,
    user: User,
):
    async with session.begin():
        await require_teacher_onboarding_scope(session, user.id, organization_id)
        central_authority = await session.scalar(
            grants_query(user.id, TEACHER_ONBOARDING_PERMISSION).where(
                TerritorialGrant.organization_id == organization_id,
                TerritorialGrant.profile == "mep_central",
            )
        )
        if central_authority is None:
            raise HTTPException(403, "Central MEP assignment permission required")
        item = await session.scalar(
            select(MepTeacherOnboarding)
            .where(
                MepTeacherOnboarding.id == onboarding_id,
                MepTeacherOnboarding.organization_id == organization_id,
            )
            .with_for_update()
        )
        institution = await session.scalar(
            select(Institution).where(
                Institution.id == data.institution_id,
                Institution.governing_organization_id == organization_id,
                Institution.status.in_(("active", "pending_setup")),
            )
        )
        if item is None:
            raise HTTPException(404, "Teacher onboarding unavailable")
        if institution is None:
            raise HTTPException(404, "Institution unavailable")
        await require_institution_authority(
            session, user.id, institution.id, TEACHER_ONBOARDING_PERMISSION
        )
        if item.institution_id is not None:
            if item.institution_id != institution.id or item.intended_role != data.role:
                raise HTTPException(
                    409, "Account already has an institutional assignment"
                )
            return MepTeacherInstitutionAssignmentOut(
                onboarding_id=item.id, institution_id=institution.id
            )
        if data.role == "administrator":
            await require_central(
                session, user.id, organization_id, CENTRAL_ADMIN_PERMISSION
            )
        if data.role == "director":
            if item.user_id is None:
                raise HTTPException(
                    409, "Activate the account before requesting a director appointment"
                )
            await request_director_in_transaction(
                session,
                user,
                institution.id,
                DirectorIn(
                    candidate_user_id=item.user_id,
                    reason="MEP institutional assignment",
                ),
            )
        item.institution_id = institution.id
        item.intended_role = data.role
        item.institution_assigned_by = user.id
        if item.user_id is not None:
            await activate_teacher_membership(session, item, item.user_id, user.id)
        session.add(
            AuditEvent(
                actor_id=user.id,
                organization_id=organization_id,
                institution_id=institution.id,
                action="mep.teacher_onboarding_institution_assigned",
                target_id=item.id,
            )
        )
    return MepTeacherInstitutionAssignmentOut(
        onboarding_id=onboarding_id, institution_id=data.institution_id
    )


@router.post(
    "/auth/mep-teacher-activation-name", response_model=MepTeacherActivationNameOut
)
async def mep_teacher_activation_name(
    data: MepTeacherActivationTokenIn, request: Request, session: Session
):
    browser_origin(request)
    settings = activation_settings()
    if settings is None or settings.enrollment_activation_secret is None:
        raise HTTPException(503, "Activation unavailable")
    item = await session.get(
        MepTeacherOnboarding, uuid.UUID(hex=data.token.split(".")[0])
    )
    if item is None or not valid_token(
        item, data.token, settings.enrollment_activation_secret.get_secret_value()
    ):
        raise HTTPException(400, "Invalid or expired activation")
    return MepTeacherActivationNameOut(
        name=item.full_name, login_email=item.login_email
    )


@router.post("/auth/activate-mep-teacher", status_code=204)
async def activate_mep_teacher(
    data: MepTeacherActivationIn, request: Request, session: Session
):
    browser_origin(request)
    settings = activation_settings()
    if settings is None or settings.enrollment_activation_secret is None:
        raise HTTPException(503, "Activation unavailable")
    async with session.begin():
        item = await session.get(
            MepTeacherOnboarding,
            uuid.UUID(hex=data.token.split(".")[0]),
            with_for_update=True,
        )
        if item is None or not valid_token(
            item, data.token, settings.enrollment_activation_secret.get_secret_value()
        ):
            raise HTTPException(400, "Invalid or expired activation")
        user_id = await provision_auth_user(session, item, data.password)
        session.add(
            Profile(id=user_id, email=item.login_email, display_name=item.full_name)
        )
        await session.flush()
        item.user_id = user_id
        item.status = "activated"
        item.activated_at = now_utc()
        session.add(
            AuditEvent(
                actor_id=item.created_by,
                organization_id=item.organization_id,
                action="mep.teacher_onboarding_activated",
                target_id=user_id,
                reason="Activation privacy notice accepted: CR-8968 v1",
            )
        )
        await activate_teacher_membership(
            session,
            item,
            user_id,
            item.institution_assigned_by or item.created_by,
        )
