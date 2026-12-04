import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session
from app.documents_rag import curriculum, service, storage
from app.documents_rag import models as m
from app.documents_rag import plans as plan_service
from app.documents_rag import repository as repo
from app.documents_rag import schemas as s
from app.documents_rag.providers import AIProvider, get_provider
from app.identity_access.auth import CurrentUser, current_user
from app.tenancy.repository import audit

router = APIRouter(
    prefix="/api/v1/institutions/{institution_id}/curriculum", tags=["curriculum-rag"]
)
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]
Provider = Annotated[AIProvider, Depends(get_provider)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


def document_view(item):
    return {
        "id": item.id,
        "title": item.title,
        "scope": item.scope,
        "provenance": item.provenance,
        "license": item.license,
        "program_id": item.program_id,
        "level_id": item.level_id,
        "subject_id": item.subject_id,
    }


def version_view(item):
    return {
        "id": item.id,
        "document_id": item.document_id,
        "number": item.number,
        "revision": item.revision,
        "status": item.status,
        "pages": item.pages,
        "proposal": item.proposal,
        "created_at": item.created_at,
    }


async def can_review(session, actor, institution):
    try:
        await service.permit(session, actor, institution, "curriculum:publish")
        return True
    except HTTPException as exc:
        if exc.status_code != 403:
            raise
        return False


async def version_access(session, actor, institution, version_id):
    await service.permit(session, actor, institution)
    version = await session.get(m.Version, version_id)
    if not version:
        raise HTTPException(404, "Version unavailable")
    accessible = await session.scalar(
        repo.readable_versions(institution, actor).where(m.Version.id == version_id)
    )
    if accessible:
        return version
    document = await service.document_access(
        session, actor, institution, version.document_id
    )
    if document.owner_id != actor and not await can_review(session, actor, institution):
        raise HTTPException(404, "Version unavailable")
    return version


@router.get("/capabilities")
async def capabilities(institution_id: uuid.UUID, session: Session, user: User):
    await service.permit(session, user.id, institution_id)
    settings = get_settings()
    return {
        "review": await can_review(session, user.id, institution_id),
        "ai_available": bool(
            settings.ai_api_url
            and settings.ai_chat_model
            and settings.ai_embedding_model
        ),
        "storage_available": bool(settings.supabase_storage_secret_key),
    }


@router.get("/documents", response_model=list[s.DocumentOut])
async def documents(
    institution_id: uuid.UUID,
    session: Session,
    user: User,
    limit: Limit = 30,
    offset: Offset = 0,
    search: Annotated[str, Query(max_length=100)] = "",
):
    await service.permit(session, user.id, institution_id)
    published = select(m.Version.document_id).where(
        m.Version.id.in_(repo.readable_versions(institution_id, user.id))
    )
    query = select(m.Document).where(
        or_(
            m.Document.id.in_(published),
            (m.Document.institution_id == institution_id)
            & (m.Document.owner_id == user.id),
        )
    )
    if await can_review(session, user.id, institution_id):
        query = select(m.Document).where(
            or_(
                m.Document.id.in_(published),
                (m.Document.institution_id == institution_id)
                & or_(m.Document.scope != "personal", m.Document.owner_id == user.id),
            )
        )
    query = (
        query.where(m.Document.title.ilike(f"%{search}%"))
        .order_by(m.Document.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return [document_view(item) for item in (await session.scalars(query)).all()]


@router.get("/official-sources")
async def official_sources(institution_id: uuid.UUID, session: Session, user: User):
    await service.permit(session, user.id, institution_id)
    rows = (
        await session.execute(
            select(m.Document, m.Version)
            .join(m.Version, m.Version.document_id == m.Document.id)
            .where(m.Document.scope == "official", m.Version.status == "published")
            .limit(100)
        )
    ).all()
    return [
        {
            "document": document_view(document),
            "version_id": version.id,
            "number": version.number,
        }
        for document, version in rows
    ]


@router.post("/documents", status_code=201, response_model=s.DocumentOut)
async def create(
    institution_id: uuid.UUID, data: s.DocumentIn, session: Session, user: User
):
    return document_view(
        await service.create_document(session, user.id, institution_id, data)
    )


@router.get("/documents/{document_id}/versions", response_model=list[s.VersionOut])
async def versions(
    institution_id: uuid.UUID, document_id: uuid.UUID, session: Session, user: User
):
    await service.permit(session, user.id, institution_id)
    document = await session.get(m.Document, document_id)
    if not document:
        raise HTTPException(404, "Document unavailable")
    query = select(m.Version).where(m.Version.document_id == document_id)
    if not (
        document.institution_id == institution_id
        and (
            document.owner_id == user.id
            or document.scope != "personal"
            and await can_review(session, user.id, institution_id)
        )
    ):
        query = query.where(
            m.Version.id.in_(repo.readable_versions(institution_id, user.id))
        )
    return [
        version_view(item)
        for item in (
            await session.scalars(query.order_by(m.Version.number.desc()).limit(100))
        ).all()
    ]


@router.post(
    "/documents/{document_id}/versions", status_code=201, response_model=s.VersionOut
)
async def upload(
    institution_id: uuid.UUID,
    document_id: uuid.UUID,
    request: Request,
    session: Session,
    user: User,
):
    payload = bytearray()
    async for chunk in request.stream():
        payload.extend(chunk)
        if len(payload) > get_settings().document_max_bytes:
            raise HTTPException(413, "Document size limit exceeded")
    return version_view(
        await service.upload_version(
            session, user.id, institution_id, document_id, bytes(payload)
        )
    )


@router.get("/versions/{version_id}", response_model=s.VersionDetailOut)
async def version(
    institution_id: uuid.UUID, version_id: uuid.UUID, session: Session, user: User
):
    item = await version_access(session, user.id, institution_id, version_id)
    document = await session.get(m.Document, item.document_id)
    if document is None:
        raise HTTPException(404, "Document unavailable")
    job = await session.scalar(select(m.Job).where(m.Job.version_id == item.id))
    reviewer = await can_review(session, user.id, institution_id)
    return {
        **version_view(item),
        "review_allowed": (
            document.scope == "personal" and document.owner_id == user.id
        )
        or reviewer,
        "scope_review_allowed": reviewer and document.institution_id == institution_id,
        "job": {
            "status": job.status,
            "processing_mode": job.processing_mode,
            "progress": job.progress,
            "attempts": job.attempts,
            "error_code": job.error_code,
            "metrics": job.metrics,
        }
        if job
        else None,
    }


@router.post("/versions/{version_id}/retry")
async def retry(
    institution_id: uuid.UUID, version_id: uuid.UUID, session: Session, user: User
):
    async with session.begin():
        item = await session.get(m.Version, version_id)
        if not item:
            raise HTTPException(404, "Version unavailable")
        await service.document_access(
            session, user.id, institution_id, item.document_id, write=True
        )
        job = await session.scalar(
            select(m.Job).where(m.Job.version_id == item.id).with_for_update()
        )
        if not job or job.status != "failed" or item.status != "failed":
            raise HTTPException(409, "Only failed processing can be retried")
        from app.identity_access.models import now_utc

        job.status, job.attempts, job.next_run, job.error_code = (
            "queued",
            0,
            now_utc(),
            None,
        )
        item.status = "uploaded"
        audit(
            session,
            user.id,
            "curriculum.processing.retried",
            institution_id=institution_id,
            target_id=item.id,
        )
    return {"status": "queued"}


@router.post("/versions/{version_id}/scope-review")
async def scope_review(
    institution_id: uuid.UUID, version_id: uuid.UUID, session: Session, user: User
):
    return await service.queue_scope_review(
        session, user.id, institution_id, version_id
    )


@router.put("/versions/{version_id}/review", response_model=s.VersionOut)
async def review(
    institution_id: uuid.UUID,
    version_id: uuid.UUID,
    data: s.ReviewIn,
    session: Session,
    user: User,
):
    return version_view(
        await service.review(session, user.id, institution_id, version_id, data)
    )


@router.post("/versions/{version_id}/publish", response_model=s.VersionOut)
async def publish(
    institution_id: uuid.UUID, version_id: uuid.UUID, session: Session, user: User
):
    return version_view(
        await service.publish(session, user.id, institution_id, version_id)
    )


@router.post("/versions/{version_id}/adopt")
async def adopt(
    institution_id: uuid.UUID, version_id: uuid.UUID, session: Session, user: User
):
    return await service.adopt(session, user.id, institution_id, version_id)


@router.get("/versions/{version_id}/source")
async def source(
    institution_id: uuid.UUID, version_id: uuid.UUID, session: Session, user: User
):
    item = await version_access(session, user.id, institution_id, version_id)
    return {"url": await storage.signed_url(item.object_key), "expires_in": 60}


@router.get("/versions/{version_id}/chunks")
async def chunks(
    institution_id: uuid.UUID,
    version_id: uuid.UUID,
    session: Session,
    user: User,
    page: Annotated[int, Query(ge=1)] = 1,
):
    await version_access(session, user.id, institution_id, version_id)
    rows = (
        await session.scalars(
            select(m.Chunk)
            .where(m.Chunk.version_id == version_id, m.Chunk.page == page)
            .order_by(m.Chunk.ordinal)
            .limit(30)
        )
    ).all()
    return [
        {"id": row.id, "page": row.page, "section": row.section, "text": row.text}
        for row in rows
    ]


@router.post("/chat", response_model=s.RagAnswerOut)
async def chat(
    institution_id: uuid.UUID,
    data: s.QueryIn,
    session: Session,
    user: User,
    provider: Provider,
):
    return await service.ask(session, user.id, institution_id, data, provider)


@router.get("/catalog", response_model=list[s.CurriculumOut])
async def curriculum_catalog(institution_id: uuid.UUID, session: Session, user: User):
    await service.permit(session, user.id, institution_id, "curriculum:publish")
    return (
        await session.scalars(
            select(m.Curriculum)
            .where(m.Curriculum.institution_id == institution_id)
            .order_by(m.Curriculum.title)
            .limit(100)
        )
    ).all()


@router.post("/catalog", status_code=201, response_model=s.CurriculumOut)
async def create_curriculum(
    institution_id: uuid.UUID, data: s.CurriculumIn, session: Session, user: User
):
    return await curriculum.create_curriculum(session, user.id, institution_id, data)


@router.post(
    "/catalog/{curriculum_id}/editions", status_code=201, response_model=s.EditionOut
)
async def create_edition(
    institution_id: uuid.UUID,
    curriculum_id: uuid.UUID,
    data: s.EditionIn,
    session: Session,
    user: User,
):
    return await curriculum.create_edition(
        session, user.id, institution_id, curriculum_id, data
    )


@router.get("/catalog/{curriculum_id}/editions", response_model=list[s.EditionOut])
async def list_editions(
    institution_id: uuid.UUID, curriculum_id: uuid.UUID, session: Session, user: User
):
    await service.permit(session, user.id, institution_id, "curriculum:publish")
    return (
        await session.scalars(
            select(m.CurriculumEdition)
            .where(
                m.CurriculumEdition.curriculum_id == curriculum_id,
                m.CurriculumEdition.institution_id == institution_id,
            )
            .order_by(m.CurriculumEdition.number.desc())
            .limit(100)
        )
    ).all()


@router.post("/editions/{edition_id}/publish", response_model=s.EditionOut)
async def publish_edition(
    institution_id: uuid.UUID, edition_id: uuid.UUID, session: Session, user: User
):
    return await curriculum.publish_edition(
        session, user.id, institution_id, edition_id
    )


@router.post("/assignments", status_code=201, response_model=s.AssignmentOut)
async def assign_edition(
    institution_id: uuid.UUID,
    data: s.CurriculumAssignmentIn,
    session: Session,
    user: User,
):
    return await curriculum.assign_edition(session, user.id, institution_id, data)


@router.get("/groups/{group_id}/references", response_model=list[s.GroupReferenceOut])
async def group_references(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    return await curriculum.references(session, user.id, institution_id, group_id)


@router.get("/conversations")
async def conversations(institution_id: uuid.UUID, session: Session, user: User):
    await service.permit(session, user.id, institution_id)
    rows = (
        await session.scalars(
            select(m.Conversation)
            .where(
                m.Conversation.institution_id == institution_id,
                m.Conversation.owner_id == user.id,
            )
            .order_by(m.Conversation.created_at.desc())
            .limit(100)
        )
    ).all()
    allowed = []
    for item in rows:
        if item.group_id:
            try:
                await service.teacher_group(
                    session, user.id, institution_id, item.group_id
                )
            except HTTPException as exc:
                if exc.status_code == 403:
                    continue
                raise
        allowed.append(
            {"id": item.id, "created_at": item.created_at, "group_id": item.group_id}
        )
    return allowed


@router.get("/conversations/{conversation_id}")
async def history(
    institution_id: uuid.UUID, conversation_id: uuid.UUID, session: Session, user: User
):
    await service.permit(session, user.id, institution_id)
    conversation = await session.get(m.Conversation, conversation_id)
    if (
        not conversation
        or conversation.owner_id != user.id
        or conversation.institution_id != institution_id
    ):
        raise HTTPException(404, "Conversation unavailable")
    if conversation.group_id:
        await service.teacher_group(
            session, user.id, institution_id, conversation.group_id
        )
    rows = (
        await session.scalars(
            select(m.Message)
            .where(m.Message.conversation_id == conversation_id)
            .order_by(m.Message.created_at)
            .limit(100)
        )
    ).all()
    for message in rows:
        ids = [
            uuid.UUID(citation["version_id"])
            for citation in message.response["citations"]
        ]
        if ids:
            await service.verify_versions(session, user.id, institution_id, ids)
    return [
        {"id": item.id, "prompt": item.prompt, "response": item.response}
        for item in rows
    ]


@router.post("/plans", status_code=201)
async def generate_plan(
    institution_id: uuid.UUID,
    data: s.PlanIn,
    session: Session,
    user: User,
    provider: Provider,
):
    item = await service.create_plan(session, user.id, institution_id, data, provider)
    return {"id": item.id, "revision": item.revision, "status": item.status}


@router.put("/plans/{plan_id}")
async def edit_plan(
    institution_id: uuid.UUID,
    plan_id: uuid.UUID,
    data: s.PlanEdit,
    session: Session,
    user: User,
):
    item = await service.edit_plan(session, user.id, institution_id, plan_id, data)
    return {"id": item.id, "revision": item.revision, "status": item.status}


@router.post(
    "/plans/{plan_id}/applications",
    status_code=201,
    response_model=s.PlanApplicationOut,
)
async def apply_plan(
    institution_id: uuid.UUID,
    plan_id: uuid.UUID,
    data: s.PlanApplicationIn,
    session: Session,
    user: User,
):
    return await plan_service.apply_plan(
        session, user.id, institution_id, plan_id, data
    )


@router.get(
    "/groups/{group_id}/plan-applications", response_model=list[s.PlanApplicationOut]
)
async def plan_applications(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    return await plan_service.applications(session, user.id, institution_id, group_id)


@router.patch(
    "/plan-applications/{application_id}", response_model=s.PlanApplicationOut
)
async def report_progress(
    institution_id: uuid.UUID,
    application_id: uuid.UUID,
    data: s.PlanProgressIn,
    session: Session,
    user: User,
):
    return await plan_service.report_progress(
        session, user.id, institution_id, application_id, data
    )


@router.get("/plans")
async def plans(institution_id: uuid.UUID, session: Session, user: User):
    await service.permit(session, user.id, institution_id)
    rows = (
        await session.scalars(
            select(m.Plan)
            .where(m.Plan.institution_id == institution_id, m.Plan.owner_id == user.id)
            .limit(100)
        )
    ).all()
    return [
        {
            "id": item.id,
            "group_id": item.group_id,
            "revision": item.revision,
            "status": item.status,
        }
        for item in rows
    ]


@router.get("/plans/{plan_id}/revisions")
async def plan_history(
    institution_id: uuid.UUID, plan_id: uuid.UUID, session: Session, user: User
):
    await service.permit(session, user.id, institution_id)
    item = await session.get(m.Plan, plan_id)
    if not item or item.institution_id != institution_id or item.owner_id != user.id:
        raise HTTPException(404, "Plan unavailable")
    await service.teacher_group(session, user.id, institution_id, item.group_id)
    rows = (
        await session.scalars(
            select(m.PlanRevision)
            .where(m.PlanRevision.plan_id == item.id)
            .order_by(m.PlanRevision.revision.desc())
        )
    ).all()
    for revision in rows:
        ids = [
            uuid.UUID(citation["version_id"])
            for citation in revision.content.get("citations", [])
        ]
        if ids:
            await service.verify_versions(session, user.id, institution_id, ids)
    return [
        {"revision": row.revision, "content": row.content, "created_at": row.created_at}
        for row in rows
    ]
