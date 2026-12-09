"""Freeze the published classroom planning and inputs for a single job."""

import base64
import binascii
import hashlib
import logging
import uuid

from fastapi import HTTPException
from sqlalchemy import select

from app.academic import catalog_service
from app.academic.models import OrganizationExamGuideline
from app.classroom import models as m
from app.classroom import schemas as s
from app.classroom.policies import group_access
from app.documents_rag import service as rag
from app.documents_rag import storage
from app.tenancy.models import GoverningOrganization, Institution
from app.tenancy.repository import audit

logger = logging.getLogger(__name__)


def file_key(institution, job_id, index):
    return f"question-generation/{institution}/{job_id}/{index}.pdf"


def decode_pdf(value: str) -> bytes:
    try:
        payload = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(415, "Generation attachments must be PDFs") from exc
    if len(payload) > s.GENERATION_FILE_BYTES:
        raise HTTPException(413, "Generation attachment exceeds 5 MiB")
    if not payload.startswith(b"%PDF-") or b"%%EOF" not in payload[-2048:]:
        raise HTTPException(415, "Generation attachments must be PDFs")
    return payload


async def published_planning(session, actor, institution, group, planning_id):
    organization, regulation = await catalog_service.classroom_regulation(
        session, actor, institution, group
    )
    if organization is None or regulation is None or regulation.id != planning_id:
        raise HTTPException(409, "Classroom planning changed or is unavailable")
    return organization, regulation


async def active_exam_guideline(session, institution_id, organization_id):
    institution = await session.get(Institution, institution_id)
    if institution is None or institution.governing_organization_id != organization_id:
        raise HTTPException(409, "Classroom organization changed")
    organization = await session.get(GoverningOrganization, organization_id)
    if organization is None or organization.organization_type != "MEP":
        return None
    guideline = await session.scalar(
        select(OrganizationExamGuideline).where(
            OrganizationExamGuideline.organization_id == organization_id,
            OrganizationExamGuideline.retired_at.is_(None),
        )
    )
    if guideline is None:
        raise HTTPException(409, "The MEP exam guideline has not been published")
    return guideline


async def existing_job(session, actor, institution, group, request):
    job = await session.scalar(
        select(m.GenerationJob).where(
            m.GenerationJob.owner_id == actor,
            m.GenerationJob.request_id == request.request_id,
        )
    )
    if job and (
        job.institution_id != institution
        or job.group_id != group
        or s.PlanningGenerationRequest.model_validate(job.request) != request
    ):
        raise HTTPException(409, "Request identifier already used")
    return job


async def create(session, actor, institution, group, data: s.PlanningGenerationIn):
    async with session.begin():
        await group_access(session, actor, institution, group, write=True)
        organization_id, plan = await published_planning(
            session, actor, institution, group, data.planning_id
        )
        if plan.index_status != "ready":
            raise HTTPException(409, "Classroom planning index is not ready")
        guideline = (
            await active_exam_guideline(session, institution, organization_id)
            if data.uses_exam_guideline
            else None
        )
        payloads = [decode_pdf(item.pdf_base64) for item in data.files]
        request = s.PlanningGenerationRequest(
            **data.model_dump(exclude={"files"}),
            guideline_id=guideline.id if guideline else None,
            files=[
                s.GenerationFileReference(
                    name=item.name.replace("\\", "/").rsplit("/", 1)[-1] or "PDF",
                    checksum=hashlib.sha256(payload).hexdigest(),
                )
                for item, payload in zip(data.files, payloads, strict=True)
            ],
        )
        if old := await existing_job(session, actor, institution, group, request):
            return old

    job_id = uuid.uuid4()
    uploaded = []
    committed = False
    try:
        for index, payload in enumerate(payloads):
            key = file_key(institution, job_id, index)
            uploaded.append(key)
            await storage.upload(key, payload)
        async with session.begin():
            await group_access(session, actor, institution, group, write=True)
            organization_id, _ = await published_planning(
                session, actor, institution, group, data.planning_id
            )
            current_guideline = (
                await active_exam_guideline(session, institution, organization_id)
                if data.uses_exam_guideline
                else None
            )
            if (
                current_guideline.id if current_guideline else None
            ) != request.guideline_id:
                raise HTTPException(409, "The MEP exam guideline changed")
            await session.scalar(
                select(Institution.id)
                .where(Institution.id == institution)
                .with_for_update()
            )
            if old := await existing_job(session, actor, institution, group, request):
                return old
            await rag.reserve_usage(session, institution)
            job = m.GenerationJob(
                id=job_id,
                institution_id=institution,
                group_id=group,
                owner_id=actor,
                request_id=data.request_id,
                request=request.model_dump(mode="json"),
            )
            session.add(job)
            audit(
                session,
                actor,
                "questions.generation.queued",
                institution_id=institution,
                target_id=job.id,
            )
            await session.flush()
        committed = True
        return job
    finally:
        if uploaded and not committed:
            try:
                async with session.begin():
                    stored = await session.get(m.GenerationJob, job_id)
                if stored is None:
                    for key in uploaded:
                        await storage.remove(key)
            except Exception:  # noqa: BLE001 - preserve the original enqueue outcome
                logger.warning(
                    "Could not reconcile generation input files for %s", job_id
                )
