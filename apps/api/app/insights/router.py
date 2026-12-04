import asyncio
import json
import uuid
from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.classroom.policies import group_access
from app.core.database import create_session_factory, get_session
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.browser import session_digest, session_is_active
from app.identity_access.models import now_utc
from app.insights import repository as repo
from app.insights import schemas as s
from app.insights import service

router = APIRouter(prefix="/api/v1/institutions/{institution_id}", tags=["insights"])
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]


@router.get("/monitoring/activities/{activity_id}", response_model=s.MonitoringSnapshot)
async def snapshot(
    institution_id: uuid.UUID, activity_id: uuid.UUID, session: Session, user: User
):
    return await service.monitoring_snapshot(
        session, user.id, institution_id, activity_id
    )


@router.get("/monitoring/activities/{activity_id}/stream")
async def stream(
    institution_id: uuid.UUID,
    activity_id: uuid.UUID,
    request: Request,
    session: Session,
    user: User,
):
    await service.teacher_activity(session, user.id, institution_id, activity_id)
    await session.rollback()
    actor = user.id
    digest = (
        session_digest(request) if not request.headers.get("authorization") else None
    )

    async def stream_events():
        deadline = now_utc() + timedelta(minutes=5)
        factory = create_session_factory()
        while now_utc() < deadline and not await request.is_disconnected():
            try:
                if digest and not await session_is_active(digest):
                    break
                async with factory() as fresh:
                    data = await service.monitoring_snapshot(
                        fresh, actor, institution_id, activity_id
                    )
            except Exception:  # noqa: BLE001 - close stream after permission loss or database failure
                yield "event: closed\ndata: {}\n\n"
                return
            yield (
                "event: snapshot\ndata: "
                + json.dumps(data.model_dump(mode="json"))
                + "\n\n"
            )
            await asyncio.sleep(3)
        yield "event: closed\ndata: {}\n\n"

    return StreamingResponse(
        stream_events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.post(
    "/monitoring/attempts/{attempt_id}/events",
    response_model=s.EventOut,
    status_code=201,
)
async def create_event(
    institution_id: uuid.UUID,
    attempt_id: uuid.UUID,
    data: s.BrowserEventIn,
    session: Session,
    user: User,
):
    return await service.record_event(
        session, user.id, institution_id, attempt_id, data
    )


@router.get("/monitoring/attempts/{attempt_id}/events", response_model=list[s.EventOut])
async def events(
    institution_id: uuid.UUID,
    attempt_id: uuid.UUID,
    session: Session,
    user: User,
    kind: str | None = Query(None, max_length=30),
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = Query(100, ge=1, le=200),
):
    return await service.list_events(
        session,
        user.id,
        institution_id,
        attempt_id,
        kind=kind,
        since=since,
        until=until,
        limit=limit,
    )


@router.get(
    "/monitoring/attempts/{attempt_id}/reviews", response_model=list[s.ReviewOut]
)
async def reviews(
    institution_id: uuid.UUID, attempt_id: uuid.UUID, session: Session, user: User
):
    return await service.list_reviews(session, user.id, institution_id, attempt_id)


@router.post(
    "/monitoring/attempts/{attempt_id}/reviews",
    response_model=s.ReviewOut,
    status_code=201,
)
async def review(
    institution_id: uuid.UUID,
    attempt_id: uuid.UUID,
    data: s.ReviewIn,
    session: Session,
    user: User,
):
    return await service.review_incident(
        session, user.id, institution_id, attempt_id, data
    )


@router.get("/analytics/groups/{group_id}", response_model=s.AnalyticsOut)
async def analytics(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    return await service.group_analytics(session, user.id, institution_id, group_id)


@router.get("/coverage/groups/{group_id}", response_model=s.CoverageOut)
async def coverage(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    version_id: uuid.UUID,
    session: Session,
    user: User,
):
    return await service.coverage(
        session, user.id, institution_id, group_id, version_id
    )


@router.get("/coverage/groups/{group_id}/versions")
async def versions(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    return await service.coverage_versions(session, user.id, institution_id, group_id)


@router.post(
    "/coverage/groups/{group_id}/links",
    response_model=s.CoverageLinkOut,
    status_code=201,
)
async def link(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    data: s.CoverageLinkIn,
    session: Session,
    user: User,
):
    return await service.link_coverage(session, user.id, institution_id, group_id, data)


@router.post(
    "/recommendations/groups/{group_id}",
    response_model=s.RecommendationOut,
    status_code=202,
)
async def request_recommendation(
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    data: s.RecommendationIn,
    session: Session,
    user: User,
):
    return await service.request_recommendation(
        session, user.id, institution_id, group_id, data
    )


@router.get(
    "/recommendations/groups/{group_id}", response_model=list[s.RecommendationOut]
)
async def recommendations(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    if not await group_access(session, user.id, institution_id, group_id):
        raise HTTPException(403, "Teaching assignment required")
    return await repo.recommendations(session, institution_id, group_id)


@router.get("/recommendations/{job_id}", response_model=s.RecommendationOut)
async def recommendation(
    institution_id: uuid.UUID, job_id: uuid.UUID, session: Session, user: User
):
    return await service.recommendation(session, user.id, institution_id, job_id)


@router.post("/recommendations/{job_id}/review", response_model=s.RecommendationOut)
async def review_recommendation(
    institution_id: uuid.UUID,
    job_id: uuid.UUID,
    data: s.RecommendationReviewIn,
    session: Session,
    user: User,
):
    return await service.review_recommendation(
        session, user.id, institution_id, job_id, data
    )


@router.get("/operations/usage")
async def usage(
    institution_id: uuid.UUID,
    session: Session,
    user: User,
    since: date | None = None,
    until: date | None = None,
):
    today = now_utc().date()
    return await service.operational_usage(
        session,
        user.id,
        institution_id,
        since or today - timedelta(days=30),
        until or today,
    )
