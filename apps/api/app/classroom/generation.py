"""Teacher-only generation requests and trusted citation provenance."""

from fastapi import HTTPException
from sqlalchemy import select

from app.academic.models import Group, Offering, ProgramSubject
from app.classroom import models as m
from app.classroom import repository as repo
from app.classroom import schemas as s
from app.classroom.policies import group_access
from app.documents_rag import curriculum
from app.documents_rag import service as rag
from app.identity_access.models import now_utc
from app.tenancy.models import Institution
from app.tenancy.repository import audit


async def subject_for_group(session, institution, group):
    subject = await session.scalar(
        select(ProgramSubject.subject_id)
        .join(Offering, Offering.program_subject_id == ProgramSubject.id)
        .join(Group, Group.offering_id == Offering.id)
        .where(Group.id == group, Group.institution_id == institution)
    )
    if subject is None:
        raise HTTPException(404, "Group subject unavailable")
    return subject


async def create(session, actor, institution, group, data: s.GenerationIn):
    async with session.begin():
        await group_access(session, actor, institution, group, write=True)
        _, _, versions = await curriculum.contextual_sources(
            session, actor, institution, group, data.version_ids
        )
        if not versions:
            raise HTTPException(422, "No contextual curriculum evidence")
        # Serialize idempotency and quota reservations for this institution.
        await session.scalar(
            select(Institution).where(Institution.id == institution).with_for_update()
        )
        old = await session.scalar(
            select(m.GenerationJob).where(
                m.GenerationJob.owner_id == actor,
                m.GenerationJob.request_id == data.request_id,
            )
        )
        if old:
            if (
                old.group_id != group
                or old.institution_id != institution
                or old.request != data.model_dump(mode="json")
            ):
                raise HTTPException(409, "Request identifier already used")
            return old
        await rag.reserve_usage(session, institution)
        job = m.GenerationJob(
            institution_id=institution,
            group_id=group,
            owner_id=actor,
            request_id=data.request_id,
            request=data.model_dump(mode="json"),
        )
        session.add(job)
        await session.flush()
        audit(
            session,
            actor,
            "questions.generation.queued",
            institution_id=institution,
            target_id=job.id,
        )
    return job


async def read(session, actor, institution, group, job_id):
    await group_access(session, actor, institution, group, write=True)
    job = await repo.generation_job(session, institution, group, actor, job_id)
    if job is None or job.usage.get("discarded"):
        raise HTTPException(404, "Generation unavailable")
    if "planning_id" in job.request:
        from app.classroom.planning_generation import published_planning

        data = s.PlanningGenerationRequest.model_validate(job.request)
        await published_planning(session, actor, institution, group, data.planning_id)
    else:
        await rag.verify_versions(
            session,
            actor,
            institution,
            s.GenerationIn.model_validate(job.request).version_ids,
        )
    return job


async def retry(session, actor, institution, group, job_id):
    async with session.begin():
        await group_access(session, actor, institution, group, write=True)
        job = await repo.generation_job(
            session, institution, group, actor, job_id, lock=True
        )
        if job is None or job.usage.get("history_hidden"):
            raise HTTPException(404, "Generation unavailable")
        if job.status != "failed":
            raise HTTPException(409, "Only failed generations can be retried")
        # Keep the job ID because the supplementary PDFs are stored under it.
        await session.scalar(
            select(Institution).where(Institution.id == institution).with_for_update()
        )
        await rag.reserve_usage(session, institution)
        job.status = "queued"
        job.attempts = 0
        job.error_code = None
        job.results = []
        job.lease_token = None
        job.lease_until = None
        job.next_run = now_utc()
        audit(
            session,
            actor,
            "questions.generation.retried",
            institution_id=institution,
            target_id=job.id,
        )
    return job


async def provenance(session, actor, institution, group, job_id, index):
    job = await read(session, actor, institution, group, job_id)
    if job.status != "ready" or index is None or index >= len(job.results):
        raise HTTPException(422, "Generated question unavailable")
    if "content" not in job.results[index]:
        raise HTTPException(422, "Generated question unavailable")
    return {
        "sources": job.results[index]["sources"],
        "generation_model": job.usage.get("model"),
    }
