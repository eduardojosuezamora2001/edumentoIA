"""Organization-level MEP guidelines for written assessments."""

import hashlib
import logging
import uuid
from datetime import datetime
from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import OrganizationExamGuideline
from app.classroom.policies import group_access
from app.core.config import get_settings
from app.core.database import get_session
from app.documents_rag import storage
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.models import now_utc
from app.identity_access.policies import require_organization
from app.tenancy.models import GoverningOrganization, Institution
from app.tenancy.repository import audit

router = APIRouter(tags=["academic-exam-guidelines"])
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]
logger = logging.getLogger(__name__)


class GuidelineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: int
    title: str
    source_url: str
    published_at: datetime
    size: int


class InstitutionGuidelineOut(BaseModel):
    required: bool
    guideline: GuidelineOut | None


class GuidelinePublishQuery(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    source_url: str = Field(min_length=8, max_length=1000)


def _official_source(value: str) -> bool:
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    return (
        parsed.scheme == "https"
        and (host == "mep.go.cr" or host.endswith(".mep.go.cr"))
        and parsed.username is None
        and parsed.password is None
    )


def _key(organization_id: uuid.UUID, guideline_id: uuid.UUID) -> str:
    return f"organization-exam-guidelines/{organization_id}/{guideline_id}.pdf"


async def _organization(
    session: AsyncSession, actor: uuid.UUID, organization_id: uuid.UUID
):
    await require_organization(
        session, actor, organization_id, "regulations:publish", jurisdiction=None
    )
    organization = await session.get(GoverningOrganization, organization_id)
    if organization is None or organization.organization_type != "MEP":
        raise HTTPException(404, "MEP organization unavailable")
    return organization


async def _active(session: AsyncSession, organization_id: uuid.UUID):
    return await session.scalar(
        select(OrganizationExamGuideline).where(
            OrganizationExamGuideline.organization_id == organization_id,
            OrganizationExamGuideline.retired_at.is_(None),
        )
    )


@router.get(
    "/organizations/{organization_id}/academic-guidelines/exam",
    response_model=GuidelineOut | None,
)
async def read_organization_guideline(
    organization_id: uuid.UUID,
    session: Session,
    user: User,
):
    await _organization(session, user.id, organization_id)
    return await _active(session, organization_id)


@router.post(
    "/organizations/{organization_id}/academic-guidelines/exam",
    response_model=GuidelineOut,
    status_code=201,
)
async def publish_organization_guideline(
    organization_id: uuid.UUID,
    request: Request,
    data: Annotated[GuidelinePublishQuery, Query()],
    session: Session,
    user: User,
):
    if request.headers.get("content-type") != "application/pdf":
        raise HTTPException(415, "A PDF file is required")
    if not _official_source(data.source_url):
        raise HTTPException(422, "The reference must be an official MEP HTTPS URL")
    await _organization(session, user.id, organization_id)
    await session.rollback()
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > get_settings().document_max_bytes:
            raise HTTPException(413, "Document size limit exceeded")
        payload.extend(chunk)
    contents = bytes(payload)
    if not contents.startswith(b"%PDF-") or b"%%EOF" not in contents[-2048:]:
        raise HTTPException(415, "A valid PDF file is required")

    guideline_id = uuid.uuid4()
    object_key = _key(organization_id, guideline_id)
    uploaded = False
    try:
        async with session.begin():
            await _organization(session, user.id, organization_id)
            await session.scalar(
                select(GoverningOrganization)
                .where(GoverningOrganization.id == organization_id)
                .with_for_update()
            )
            active = await session.scalar(
                select(OrganizationExamGuideline)
                .where(
                    OrganizationExamGuideline.organization_id == organization_id,
                    OrganizationExamGuideline.retired_at.is_(None),
                )
                .with_for_update()
            )
            checksum = hashlib.sha256(contents).hexdigest()
            if active and (active.title, active.source_url, active.checksum) == (
                data.title.strip(),
                data.source_url.strip(),
                checksum,
            ):
                return active
            number = (
                await session.scalar(
                    select(func.max(OrganizationExamGuideline.number)).where(
                        OrganizationExamGuideline.organization_id == organization_id
                    )
                )
                or 0
            ) + 1
            await storage.upload(object_key, contents)
            uploaded = True
            if active:
                active.retired_at = now_utc()
            guideline = OrganizationExamGuideline(
                id=guideline_id,
                organization_id=organization_id,
                number=number,
                title=data.title.strip(),
                source_url=data.source_url.strip(),
                checksum=checksum,
                size=len(contents),
                object_key=object_key,
                published_by=user.id,
                published_at=now_utc(),
            )
            session.add(guideline)
            audit(
                session,
                user.id,
                "academic_exam_guideline.published",
                organization_id=organization_id,
                target_id=guideline_id,
            )
            await session.flush()
        return guideline
    except Exception:
        if uploaded:
            try:
                await storage.remove(object_key)
            except HTTPException:
                logger.warning(
                    "Could not remove uncommitted exam guideline %s", guideline_id
                )
        raise


@router.get(
    "/organizations/{organization_id}/academic-guidelines/exam/source",
)
async def organization_guideline_source(
    organization_id: uuid.UUID,
    session: Session,
    user: User,
):
    await _organization(session, user.id, organization_id)
    item = await _active(session, organization_id)
    if item is None:
        raise HTTPException(404, "Exam guideline unavailable")
    return {"url": await storage.signed_url(item.object_key), "expires_in": 60}


@router.get(
    "/institutions/{institution_id}/classrooms/{group_id}/exam-guideline",
    response_model=InstitutionGuidelineOut,
)
async def institution_guideline(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    session: Session,
    user: User,
):
    await group_access(session, user.id, institution_id, group_id)
    institution = await session.get(Institution, institution_id)
    if institution is None:
        raise HTTPException(404, "Institution unavailable")
    organization = await session.get(
        GoverningOrganization, institution.governing_organization_id
    )
    required = organization is not None and organization.organization_type == "MEP"
    guideline = None
    if required and organization is not None:
        item = await _active(session, organization.id)
        guideline = GuidelineOut.model_validate(item) if item is not None else None
    return InstitutionGuidelineOut(
        required=required,
        guideline=guideline,
    )


@router.get(
    "/institutions/{institution_id}/classrooms/{group_id}/exam-guideline/source",
)
async def institution_guideline_source(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    session: Session,
    user: User,
):
    await group_access(session, user.id, institution_id, group_id)
    institution = await session.get(Institution, institution_id)
    if institution is None:
        raise HTTPException(404, "Institution unavailable")
    organization = await session.get(
        GoverningOrganization, institution.governing_organization_id
    )
    if organization is None or organization.organization_type != "MEP":
        raise HTTPException(404, "Exam guideline unavailable")
    item = await _active(session, organization.id)
    if item is None:
        raise HTTPException(404, "Exam guideline unavailable")
    return {"url": await storage.signed_url(item.object_key), "expires_in": 60}
