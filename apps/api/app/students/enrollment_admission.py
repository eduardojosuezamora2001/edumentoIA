"""Register in-person enrollments and provision accounts after email activation."""

import asyncio
import hmac
import re
import smtplib
import ssl
from datetime import date, timedelta, timezone
from email.message import EmailMessage
from typing import Annotated, Literal, LiteralString
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_core import InitErrorDetails, PydanticCustomError
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.service import lock_configuration, require_manager
from app.classroom.models import Participant
from app.core.config import get_settings
from app.identity_access.browser import browser_origin
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    Role,
    now_utc,
)
from app.students import models, repository, schemas, sections
from app.students.router import Session, User
from app.tenancy.repository import audit

router = APIRouter(prefix="/api/v1", tags=["enrollment-admission"])
Email = Annotated[
    str,
    StringConstraints(
        max_length=254,
        pattern=r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$",
    ),
]
Name = Annotated[
    str, StringConstraints(min_length=2, max_length=160, pattern=r"^[^\x00-\x1f\x7f]+$")
]
Identity = Annotated[
    str,
    StringConstraints(
        min_length=4, max_length=40, pattern=r"^[a-zA-Z0-9]+(?:[ -][a-zA-Z0-9]+)*$"
    ),
]
Activation = models.EnrollmentActivation


class Person(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: Name
    identity_number: Identity


class Applicant(Person):
    birth_date: date
    section_id: UUID | None = None
    relationship: Literal["Padre", "Madre", "Hermano", "Tutor legal"] | None = None

    @field_validator("birth_date", mode="before")
    @classmethod
    def validate_birth_format(cls, value: object):
        if (
            type(value) is date
            or isinstance(value, str)
            and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)
        ):
            return value
        raise ValueError("Expected a calendar date")


class Guardian(Person):
    email: Email


def identity_key(value: str) -> str:
    return re.sub(r"[ -]", "", value).upper()


def age_on(birth: date, today: date) -> int:
    return (today.year - birth.year) - (
        (today.month, today.day) < (birth.month, birth.day)
    )


def is_adult(birth: date, today: date) -> bool:
    return age_on(birth, today) >= 18


class AdmissionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    batch_id: UUID
    guardian: Guardian | None = None
    adult_email: Email | None = None
    students: list[Applicant] = Field(min_length=1, max_length=10)
    verified: StrictBool

    @model_validator(mode="after")
    def validate_family(self):
        today = now_utc().astimezone(timezone(timedelta(hours=-6))).date()
        errors: list[InitErrorDetails] = []

        def issue(path: tuple[str | int, ...], code: LiteralString):
            errors.append(
                {
                    "loc": path,
                    "type": PydanticCustomError(code, "Invalid enrollment field"),
                    "input": None,
                }
            )

        if not self.verified:
            issue(("verified",), "enrollment_verification")
        if self.guardian:
            if self.adult_email:
                issue(("adult_email",), "enrollment_mode")
        else:
            if not self.adult_email:
                issue(("adult_email",), "missing")
            if len(self.students) != 1:
                issue(("students",), "enrollment_mode")

        identities = (
            {identity_key(self.guardian.identity_number)} if self.guardian else set()
        )
        for index, student in enumerate(self.students):
            path = ("students", index)
            identity = identity_key(student.identity_number)
            if identity in identities:
                issue((*path, "identity_number"), "enrollment_duplicate_identity")
            identities.add(identity)
            if self.guardian:
                if not 5 <= age_on(student.birth_date, today) <= 17:
                    issue((*path, "birth_date"), "enrollment_minor_age")
                if not student.relationship:
                    issue((*path, "relationship"), "missing")
            else:
                if not is_adult(student.birth_date, today):
                    issue((*path, "birth_date"), "enrollment_adult_age")
                if student.relationship:
                    issue((*path, "relationship"), "enrollment_mode")
        if errors:
            raise ValidationError.from_exception_data(type(self).__name__, errors)
        return self


class AdmissionOut(BaseModel):
    batch_id: UUID
    email_status: Literal["sent", "failed", "unconfigured", "complete"]


class ActivationLinkIn(BaseModel):
    token: str = Field(pattern=r"^[0-9a-f]{32}\.[0-9a-f]{64}$")


class ActivateIn(ActivationLinkIn):
    password: str = Field(min_length=12, max_length=72)
    privacy_accepted: Literal[True]


class ActivationNameOut(BaseModel):
    name: str


def delivery_settings():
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


def activation_token(item: Activation, secret: str) -> str:
    signed = f"enrollment:v1:{item.id.hex}:{int(item.expires_at.timestamp())}"
    return (
        f"{item.id.hex}.{hmac.digest(secret.encode(), signed.encode(), 'sha256').hex()}"
    )


async def auth_identity(session: AsyncSession, email: str):
    result = await session.execute(
        text(
            "SELECT id, raw_app_meta_data ->> 'enrollment_activation' AS activation "
            "FROM auth.users WHERE lower(email) = :email AND deleted_at IS NULL"
        ),
        {"email": email},
    )
    return result.mappings().one_or_none()


async def new_account(session: AsyncSession, **fields) -> Activation:
    if await auth_identity(session, fields["login_email"]):
        raise HTTPException(409, "Enrollment identity already exists")
    item = Activation(**fields)
    session.add(item)
    await session.flush()
    return item


async def link_guardian(
    session: AsyncSession, guardian: Activation, student: Activation
):
    if guardian.user_id is None:
        return
    if not await repository.guardian_member(
        session, guardian.institution_id, guardian.user_id
    ):
        raise HTTPException(409, "Guardian membership unavailable")
    session.add(
        models.GuardianLink(
            institution_id=student.institution_id,
            record_id=student.record_id,
            guardian_user_id=guardian.user_id,
            relationship_type=student.relationship,
            evidence_ref=f"in-person-enrollment:{student.id}",
            verified_by=student.registrar_id,
            can_view_attendance=True,
            can_view_grades=True,
        )
    )
    audit(
        session,
        student.registrar_id,
        "guardian.linked",
        institution_id=student.institution_id,
        target_id=student.record_id,
    )


async def register(
    session: AsyncSession, actor: UUID, institution: UUID, data: AdmissionIn
):
    await lock_configuration(session, institution)
    if await session.scalar(
        select(Activation.id)
        .where(
            Activation.institution_id == institution,
            Activation.batch_id == data.batch_id,
        )
        .limit(1)
    ):
        return
    fields = {
        "institution_id": institution,
        "batch_id": data.batch_id,
        "registrar_id": actor,
        "expires_at": now_utc() + timedelta(days=2),
    }
    guardian = None
    if data.guardian:
        contact = data.guardian.email.lower()
        identity = identity_key(data.guardian.identity_number)
        guardian = await session.scalar(
            select(Activation).where(
                Activation.institution_id == institution,
                Activation.role == "guardian",
                Activation.identity_number == identity,
            )
        )
        if guardian is not None and guardian.contact_email != contact:
            raise HTTPException(409, "Enrollment identity already exists")
        if guardian is None:
            guardian = await new_account(
                session,
                **fields,
                id=uuid4(),
                name=data.guardian.name,
                identity_number=identity,
                role="guardian",
                login_email=contact,
                contact_email=contact,
            )
    else:
        assert data.adult_email is not None
        contact = data.adult_email.lower()
    for index, applicant in enumerate(data.students):
        student = models.Student()
        session.add(student)
        await session.flush()
        record = models.StudentInstitutionRecord(
            institution_id=institution,
            student_id=student.id,
            display_name=applicant.name,
        )
        session.add(record)
        await session.flush()
        item_id = uuid4()
        item = await new_account(
            session,
            **fields,
            id=item_id,
            name=applicant.name,
            identity_number=identity_key(applicant.identity_number),
            birth_date=applicant.birth_date,
            role="student",
            login_email=f"{item_id.hex}@students.edumentor.example.test"
            if guardian
            else contact,
            contact_email=contact,
            record_id=record.id,
            guardian_id=guardian.id if guardian else None,
            relationship=applicant.relationship,
        )
        if applicant.section_id is not None:
            placement_input = schemas.SectionPlacementIn(
                section_id=applicant.section_id, reason="In-person enrollment"
            )
            section_error = [
                {
                    "loc": ["body", "students", index, "section_id"],
                    "type": "enrollment_section",
                }
            ]
            try:
                placement = await sections.prepare(
                    session, institution, record.id, placement_input, lock=True
                )
            except HTTPException as exc:
                if exc.status_code != 404:
                    raise
                raise HTTPException(422, section_error) from exc
            change = await sections.preview(session, placement, lock=True)
            if change.conflicts:
                raise HTTPException(422, section_error)
            await sections.apply_placement(
                session,
                actor,
                placement,
                placement_input,
                change,
                {"optional": [], "excluded": []},
            )
        if guardian:
            await link_guardian(session, guardian, item)
        audit(
            session,
            actor,
            "student.admitted",
            institution_id=institution,
            target_id=record.id,
        )


def send_mail(settings, recipient: str, body: str):
    message = EmailMessage()
    message["From"] = settings.enrollment_email_from
    message["To"] = recipient
    message["Subject"] = "EduMentor AI: activación de cuentas"
    message.set_content(body)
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


async def deliver(
    session: AsyncSession, actor: UUID, institution: UUID, batch: UUID
) -> AdmissionOut:
    async with session.begin():
        await require_manager(session, actor, institution)
        await lock_configuration(session, institution)
        items = list(
            (
                await session.scalars(
                    select(Activation).where(
                        Activation.institution_id == institution,
                        Activation.batch_id == batch,
                    )
                )
            ).all()
        )
        students = [item for item in items if item.role == "student"]
        if not students:
            raise HTTPException(404, "Enrollment not found")
        guardian_id = students[0].guardian_id
        if guardian_id and all(item.id != guardian_id for item in items):
            guardian = await session.get(Activation, guardian_id)
            if guardian:
                items.append(guardian)
        pending = [item for item in items if item.user_id is None]
        if not pending:
            return AdmissionOut(batch_id=batch, email_status="complete")
        settings = delivery_settings()
        if settings is None or settings.enrollment_activation_secret is None:
            return AdmissionOut(batch_id=batch, email_status="unconfigured")
        now = now_utc()
        if any(
            item.last_email_attempt_at
            and now - item.last_email_attempt_at < timedelta(seconds=30)
            for item in students
        ):
            raise HTTPException(429, "Wait before resending enrollment email")
        for student in students:
            student.last_email_attempt_at = now
        lines = [
            "Establecé una contraseña para cada cuenta. Cada enlace se puede usar una sola vez y vence en un máximo de 48 horas.",
            "",
        ]
        for item in pending:
            if item.expires_at <= now:
                item.expires_at = now + timedelta(days=2)
            token = activation_token(
                item, settings.enrollment_activation_secret.get_secret_value()
            )
            lines.extend(
                [
                    f"{item.name} · {item.login_email}",
                    f"{settings.enrollment_activation_origin}/activate#{token}",
                    "",
                ]
            )
        recipient = students[0].contact_email
    try:
        await asyncio.to_thread(send_mail, settings, recipient, "\n".join(lines))
    except (OSError, smtplib.SMTPException, ValueError):
        return AdmissionOut(batch_id=batch, email_status="failed")
    return AdmissionOut(batch_id=batch, email_status="sent")


@router.post(
    "/institutions/{institution_id}/in-person-enrollments",
    response_model=AdmissionOut,
    status_code=201,
)
async def admit(institution_id: UUID, data: AdmissionIn, session: Session, user: User):
    try:
        async with session.begin():
            await require_manager(session, user.id, institution_id)
            await register(session, user.id, institution_id, data)
    except IntegrityError as exc:
        raise HTTPException(409, "Enrollment identity already exists") from exc
    return await deliver(session, user.id, institution_id, data.batch_id)


@router.post(
    "/institutions/{institution_id}/in-person-enrollments/{batch_id}/resend",
    response_model=AdmissionOut,
)
async def resend(institution_id: UUID, batch_id: UUID, session: Session, user: User):
    return await deliver(session, user.id, institution_id, batch_id)


async def provision_auth(
    session: AsyncSession, item: Activation, password: str
) -> UUID:
    settings = get_settings()
    secret = settings.supabase_storage_secret_key
    if not settings.supabase_url or not secret:
        raise HTTPException(503, "Authentication unavailable")
    existing = await auth_identity(session, item.login_email)
    marker = item.id.hex
    if existing and existing["activation"] != marker:
        raise HTTPException(409, "Enrollment identity already exists")
    key = secret.get_secret_value()
    payload = {"password": password, "email_confirm": True}
    endpoint = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users"
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    try:
        async with httpx.AsyncClient(timeout=8, headers=headers) as client:
            if existing:
                response = await client.put(
                    f"{endpoint}/{existing['id']}", json=payload
                )
            else:
                response = await client.post(
                    endpoint,
                    json={
                        **payload,
                        "email": item.login_email,
                        "app_metadata": {"enrollment_activation": marker},
                    },
                )
        if response.status_code in (400, 422):
            raise HTTPException(422, "Password or account rejected")
        if response.status_code == 429:
            raise HTTPException(429, "Try again later")
        response.raise_for_status()
        return UUID(response.json()["id"])
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise HTTPException(503, "Authentication unavailable") from exc


async def activate_account(session: AsyncSession, item: Activation, password: str):
    role_id = await session.scalar(
        select(Role.id).where(Role.scope_type == "institution", Role.name == item.role)
    )
    if role_id is None:
        raise HTTPException(503, "Enrollment role unavailable")
    record = None
    if item.role == "student":
        if item.record_id is None:
            raise HTTPException(409, "Enrollment no longer available")
        record = await repository.record(
            session, item.institution_id, item.record_id, lock=True
        )
        if not record or record.status != "active" or record.linked_user_id:
            raise HTTPException(409, "Enrollment no longer available")
    user_id = await provision_auth(session, item, password)
    session.add(Profile(id=user_id, email=item.login_email, display_name=item.name))
    await session.flush()
    member = InstitutionMembership(institution_id=item.institution_id, user_id=user_id)
    session.add(member)
    await session.flush()
    session.add(
        InstitutionMembershipRole(
            membership_id=member.id, role_id=role_id, granted_by=item.registrar_id
        )
    )
    item.user_id = user_id
    await session.flush()
    if record:
        record.linked_user_id = user_id
        groups = await session.scalars(
            select(models.Enrollment.group_id).where(
                models.Enrollment.institution_id == item.institution_id,
                models.Enrollment.record_id == record.id,
                models.Enrollment.status == "active",
            )
        )
        session.add_all(
            [
                Participant(
                    institution_id=item.institution_id,
                    group_id=group,
                    membership_id=member.id,
                )
                for group in set(groups)
            ]
        )
    else:
        children = await session.scalars(
            select(Activation).where(
                Activation.institution_id == item.institution_id,
                Activation.guardian_id == item.id,
            )
        )
        for student in children:
            await link_guardian(session, item, student)
    audit(
        session,
        item.registrar_id,
        "enrollment.account_activated",
        institution_id=item.institution_id,
        target_id=user_id,
        reason="Activation privacy notice accepted: CR-8968 v1",
    )


async def get_activation(session: AsyncSession, token: str) -> tuple[Activation, str]:
    secret = get_settings().enrollment_activation_secret
    if not secret or len(secret.get_secret_value()) < 32:
        raise HTTPException(503, "Activation unavailable")
    item = await session.get(Activation, UUID(hex=token.split(".")[0]))
    key = secret.get_secret_value()
    if item is None or not valid_activation(item, token, key):
        raise HTTPException(400, "Invalid or expired activation")
    return item, key


def valid_activation(item: Activation, token: str, key: str) -> bool:
    return (
        item.user_id is None
        and item.expires_at > now_utc()
        and hmac.compare_digest(token, activation_token(item, key))
    )


@router.post("/auth/enrollment-activation-name", response_model=ActivationNameOut)
async def activation_name(data: ActivationLinkIn, request: Request, session: Session):
    browser_origin(request)
    item, _ = await get_activation(session, data.token)
    return ActivationNameOut(name=item.name)


@router.post("/auth/activate-enrollment", status_code=204)
async def activate(data: ActivateIn, request: Request, session: Session):
    browser_origin(request)
    async with session.begin():
        item, key = await get_activation(session, data.token)
        await lock_configuration(session, item.institution_id)
        await session.refresh(item, with_for_update=True)
        if not valid_activation(item, data.token, key):
            raise HTTPException(400, "Invalid or expired activation")
        await activate_account(session, item, data.password)
