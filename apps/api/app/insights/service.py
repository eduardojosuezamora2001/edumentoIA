import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import Offering, ProgramSubject
from app.academic.service import require_manager
from app.attendance.service import staff_group_access
from app.classroom import models as classroom
from app.classroom.policies import group_access
from app.core.config import get_settings
from app.documents_rag import models as rag_models
from app.documents_rag import service as rag_service
from app.identity_access.models import now_utc
from app.insights import models as m
from app.insights import repository as repo
from app.insights import schemas as s
from app.tenancy.repository import audit


async def teacher_activity(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    activity_id: uuid.UUID,
) -> classroom.Activity:
    activity = await repo.activity(session, institution, activity_id)
    if activity is None or activity.content.get("kind") not in ("exam", "quiz"):
        raise HTTPException(404, "Exam unavailable")
    if not await group_access(session, actor, institution, activity.group_id):
        raise HTTPException(403, "Teaching assignment required")
    return activity


async def accessible_attempt(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    attempt_id: uuid.UUID,
    *,
    teacher_only: bool = False,
    lock: bool = False,
) -> tuple[classroom.Attempt, classroom.Activity, bool]:
    attempt = await repo.attempt(session, institution, attempt_id, lock=lock)
    if attempt is None:
        raise HTTPException(404, "Attempt unavailable")
    activity = await repo.activity(session, institution, attempt.activity_id)
    if activity is None or activity.content.get("kind") not in ("exam", "quiz"):
        raise HTTPException(404, "Exam unavailable")
    teacher = await group_access(session, actor, institution, activity.group_id)
    if teacher_only and not teacher:
        raise HTTPException(403, "Teaching assignment required")
    if not teacher and attempt.student_id != actor:
        raise HTTPException(404, "Attempt unavailable")
    return attempt, activity, teacher


def _event_view(item: m.MonitoringEvent) -> s.EventOut:
    return s.EventOut(
        id=item.id,
        attempt_id=item.attempt_id,
        kind=item.kind,
        source="browser",
        observed_at=item.observed_at,
        metadata=item.metadata_,
    )


async def record_event(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    attempt_id: uuid.UUID,
    data: s.BrowserEventIn,
) -> s.EventOut:
    async with session.begin():
        attempt, _, teacher = await accessible_attempt(
            session, actor, institution, attempt_id, lock=True
        )
        if teacher or attempt.student_id != actor:
            raise HTTPException(403, "Student attempt owner required")
        existing = await repo.event_by_client_id(
            session, attempt_id, data.client_event_id
        )
        if existing:
            if (
                existing.kind != data.kind
                or existing.metadata_.get("error_code") != data.error_code
            ):
                raise HTTPException(409, "Event identifier already used")
            return _event_view(existing)
        now = now_utc()
        if attempt.status != "in_progress" or attempt.expires_at <= now:
            raise HTTPException(409, "Attempt is no longer active")
        if (
            await repo.event_count_since(
                session, attempt_id, now - timedelta(minutes=1)
            )
            >= 60
        ):
            raise HTTPException(429, "Monitoring event rate exceeded")
        item = m.MonitoringEvent(
            institution_id=institution,
            attempt_id=attempt_id,
            kind=data.kind,
            source="browser",
            client_event_id=data.client_event_id,
            metadata_={
                **({"error_code": data.error_code} if data.error_code else {}),
                **(
                    {"client_reported_at": data.reported_at.isoformat()}
                    if data.reported_at
                    else {}
                ),
            },
            observed_at=now,
        )
        session.add(item)
        await session.flush()
        return _event_view(item)


async def list_events(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    attempt_id: uuid.UUID,
    *,
    kind: str | None,
    since: datetime | None,
    until: datetime | None,
    limit: int,
) -> list[s.EventOut]:
    await accessible_attempt(session, actor, institution, attempt_id)
    if since and until and since > until:
        raise HTTPException(422, "Invalid event date range")
    browser = await repo.browser_events(
        session,
        institution,
        attempt_id,
        kind=kind,
        since=since,
        until=until,
        limit=limit,
    )
    server = (
        []
        if kind and kind not in ("started", "submitted", "expired", "released")
        else await repo.server_events(
            session, institution, attempt_id, since=since, until=until, limit=limit
        )
    )
    result = [_event_view(item) for item in browser]
    for item in server:
        mapped = item.action.removeprefix("attempt.").replace("results.", "")
        if kind and mapped != kind:
            continue
        result.append(
            s.EventOut(
                id=item.id,
                attempt_id=attempt_id,
                kind=mapped,
                source="server",
                observed_at=item.created_at,
            )
        )
    return sorted(result, key=lambda value: value.observed_at, reverse=True)[:limit]


async def monitoring_snapshot(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    activity_id: uuid.UUID,
) -> s.MonitoringSnapshot:
    activity = await teacher_activity(session, actor, institution, activity_id)
    attempts = await repo.attempts_for_activity(session, institution, activity_id)
    now = now_utc()
    ids = [item.id for item in attempts]
    latest: dict[uuid.UUID, m.MonitoringEvent] = {}
    if ids:
        rows = (
            await session.scalars(
                select(m.MonitoringEvent)
                .where(
                    m.MonitoringEvent.institution_id == institution,
                    m.MonitoringEvent.attempt_id.in_(ids),
                    m.MonitoringEvent.observed_at >= now - timedelta(minutes=5),
                )
                .ext(distinct_on(m.MonitoringEvent.attempt_id))
                .order_by(
                    m.MonitoringEvent.attempt_id,
                    m.MonitoringEvent.observed_at.desc(),
                    m.MonitoringEvent.id.desc(),
                )
            )
        ).all()
        for event in rows:
            latest.setdefault(event.attempt_id, event)
    names = await repo.display_names(
        session, institution, [item.student_id for item in attempts]
    )
    total = len(activity.content.get("snapshots", []))
    result = []
    for item in attempts:
        signal = latest.get(item.id)
        if item.status != "in_progress" or item.expires_at <= now or signal is None:
            connectivity = "unknown"
        elif signal.kind == "offline" or signal.observed_at < now - timedelta(
            seconds=45
        ):
            connectivity = "offline"
        else:
            connectivity = "online"
        result.append(
            s.MonitoredAttempt(
                id=item.id,
                student_id=item.student_id,
                display_name=names.get(item.student_id),
                status=item.status,
                started_at=item.started_at,
                expires_at=item.expires_at,
                remaining_seconds=max(0, int((item.expires_at - now).total_seconds())),
                answered=len(item.answers),
                total_questions=total,
                connectivity=connectivity,
                last_activity_at=signal.observed_at if signal else item.started_at,
                latest_signal=signal.kind if signal else None,
            )
        )
    return s.MonitoringSnapshot(
        activity_id=activity.id,
        title=activity.content.get("title", ""),
        server_time=now,
        attempts=result,
    )


async def list_reviews(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    attempt_id: uuid.UUID,
) -> list[m.IncidentReview]:
    await accessible_attempt(session, actor, institution, attempt_id, teacher_only=True)
    return await repo.reviews(session, institution, attempt_id)


async def review_incident(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    attempt_id: uuid.UUID,
    data: s.ReviewIn,
) -> m.IncidentReview:
    async with session.begin():
        await accessible_attempt(
            session, actor, institution, attempt_id, teacher_only=True
        )
        if data.event_id:
            event = await session.scalar(
                select(m.MonitoringEvent).where(
                    m.MonitoringEvent.id == data.event_id,
                    m.MonitoringEvent.attempt_id == attempt_id,
                    m.MonitoringEvent.institution_id == institution,
                )
            )
            if event is None:
                raise HTTPException(422, "Event unavailable for this attempt")
        item = m.IncidentReview(
            institution_id=institution,
            attempt_id=attempt_id,
            event_id=data.event_id,
            reviewer_id=actor,
            classification=data.classification,
            observation=data.observation,
        )
        session.add(item)
        await session.flush()
        audit(
            session,
            actor,
            "exam.incident.reviewed",
            institution_id=institution,
            target_id=item.id,
        )
        return item


async def group_analytics(
    session: AsyncSession, actor: uuid.UUID, institution: uuid.UUID, group_id: uuid.UUID
) -> s.AnalyticsOut:
    group = await staff_group_access(session, actor, institution, group_id)
    offering = await session.get(Offering, group.offering_id)
    if offering is None:
        raise HTTPException(404, "Offering unavailable")
    subject_link = await session.get(ProgramSubject, offering.program_subject_id)
    if subject_link is None:
        raise HTTPException(404, "Subject unavailable")
    activities = await repo.group_activities(session, institution, group_id)
    assessments = [
        item
        for item in activities
        if item.status in ("published", "closed")
        and item.content.get("kind") in ("exam", "quiz")
    ]
    attempts = await repo.group_attempts(
        session, institution, [item.id for item in assessments]
    )
    enrollment = await repo.active_enrollment_count(session, institution, group_id)
    completed = [item for item in attempts if item.status != "in_progress"]
    released = [item for item in attempts if item.status == "released"]
    by_id = {item.id: item for item in assessments}
    percents = []
    monthly: dict[str, list[float]] = defaultdict(list)
    bins = {"0-24": 0, "25-49": 0, "50-74": 0, "75-100": 0}
    for item in released:
        activity = by_id[item.activity_id]
        maximum = sum(
            Decimal(entry["points"]) for entry in activity.content.get("snapshots", [])
        )
        if not maximum:
            continue
        earned = sum(
            Decimal(grade["points"])
            for grade in item.grades.values()
            if grade.get("points") is not None
        )
        percent = min(100.0, max(0.0, float(earned / maximum * 100)))
        percents.append(percent)
        monthly[
            item.submitted_at.strftime("%Y-%m")
            if item.submitted_at
            else item.started_at.strftime("%Y-%m")
        ].append(percent)
        bins[
            "0-24"
            if percent < 25
            else "25-49"
            if percent < 50
            else "50-74"
            if percent < 75
            else "75-100"
        ] += 1
    assignments = [
        item
        for item in activities
        if item.status in ("published", "closed")
        and item.content.get("kind") in ("assignment", "project")
    ]
    submissions = await repo.group_submissions(
        session, institution, [item.id for item in assignments]
    )
    expected = enrollment * len(assignments)
    return s.AnalyticsOut(
        group_id=group_id,
        subject_id=subject_link.subject_id,
        period_id=offering.period_id,
        enrolled=enrollment,
        assessments=len(assessments),
        students_with_attempts=len({item.student_id for item in attempts}),
        completed_attempts=len(completed),
        released_results=len(released),
        average_released_percent=round(sum(percents) / len(percents), 2)
        if percents
        else None,
        result_distribution=bins,
        activities_published=sum(item.status == "published" for item in activities),
        submissions=submissions,
        delivery_rate_percent=round(submissions / expected * 100, 2)
        if expected
        else None,
        attendance=await repo.attendance_counts(session, institution, group_id),
        monthly_released_average=[
            {
                "month": month,
                "average_percent": round(sum(values) / len(values), 2),
                "count": len(values),
            }
            for month, values in sorted(monthly.items())
        ],
    )


async def published_objectives(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
    version_id: uuid.UUID,
) -> tuple[rag_models.Version, list[tuple[int, dict]], uuid.UUID | None]:
    group = await staff_group_access(session, actor, institution, group_id)
    await rag_service.verify_versions(session, actor, institution, [version_id])
    version = await session.get(rag_models.Version, version_id)
    if version is None:
        raise HTTPException(404, "Published authorized curriculum required")
    document = await session.get(rag_models.Document, version.document_id)
    offering = await session.get(Offering, group.offering_id)
    if document is None or offering is None:
        raise HTTPException(404, "Curriculum or offering unavailable")
    subject_link = await session.get(ProgramSubject, offering.program_subject_id)
    if subject_link is None:
        raise HTTPException(404, "Subject unavailable")
    if document.subject_id and document.subject_id != subject_link.subject_id:
        raise HTTPException(422, "Curriculum subject does not match group")
    rows = [
        (index, item)
        for index, item in enumerate(version.proposal.get("items", []))
        if isinstance(item, dict)
        and item.get("kind") in ("objective", "outcome", "competency", "indicator")
    ]
    return version, rows, document.subject_id


async def coverage_versions(
    session: AsyncSession, actor: uuid.UUID, institution: uuid.UUID, group_id: uuid.UUID
) -> list[dict]:
    group = await staff_group_access(session, actor, institution, group_id)
    await rag_service.permit(session, actor, institution)
    offering = await session.get(Offering, group.offering_id)
    if offering is None:
        raise HTTPException(404, "Offering unavailable")
    subject_link = await session.get(ProgramSubject, offering.program_subject_id)
    if subject_link is None:
        raise HTTPException(404, "Subject unavailable")
    from app.documents_rag.repository import readable_versions

    rows = (
        await session.execute(
            select(rag_models.Version.id, rag_models.Document.title)
            .join(
                rag_models.Document,
                rag_models.Document.id == rag_models.Version.document_id,
            )
            .where(
                rag_models.Version.id.in_(readable_versions(institution, actor)),
                (rag_models.Document.subject_id == subject_link.subject_id)
                | rag_models.Document.subject_id.is_(None),
            )
            .order_by(rag_models.Document.title, rag_models.Version.number.desc())
            .limit(100)
        )
    ).all()
    return [{"id": version_id, "title": title} for version_id, title in rows]


async def coverage(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
    version_id: uuid.UUID,
) -> s.CoverageOut:
    _, objectives, subject_id = await published_objectives(
        session, actor, institution, group_id, version_id
    )
    links = await repo.coverage_links(session, institution, group_id, version_id)
    activity_ids = [link.activity_id for link in links if link.activity_id]
    plan_ids = [link.plan_id for link in links if link.plan_id]
    active_activities = (
        set(
            (
                await session.scalars(
                    select(classroom.Activity.id).where(
                        classroom.Activity.institution_id == institution,
                        classroom.Activity.group_id == group_id,
                        classroom.Activity.id.in_(activity_ids),
                        classroom.Activity.status.in_(("published", "closed")),
                    )
                )
            ).all()
        )
        if activity_ids
        else set()
    )
    approved_plans = (
        set(
            (
                await session.scalars(
                    select(rag_models.Plan.id).where(
                        rag_models.Plan.institution_id == institution,
                        rag_models.Plan.group_id == group_id,
                        rag_models.Plan.id.in_(plan_ids),
                        rag_models.Plan.status == "approved",
                    )
                )
            ).all()
        )
        if plan_ids
        else set()
    )
    items = []
    for index, objective in objectives:
        planned = sum(
            link.objective_index == index and link.plan_id in approved_plans
            for link in links
        )
        worked = sum(
            link.objective_index == index and link.activity_id in active_activities
            for link in links
        )
        items.append(
            s.CoverageItem(
                index=index,
                label=objective.get("label", ""),
                kind=objective["kind"],
                planned_count=planned,
                activity_count=worked,
                worked=worked > 0,
            )
        )
    return s.CoverageOut(
        version_id=version_id,
        group_id=group_id,
        subject_id=subject_id,
        items=items,
        linked_activity_count=sum(item.worked for item in items),
        unlinked_count=sum(not item.worked for item in items),
    )


async def link_coverage(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
    data: s.CoverageLinkIn,
) -> m.CoverageLink:
    async with session.begin():
        if not await group_access(session, actor, institution, group_id, write=True):
            raise HTTPException(403, "Teaching assignment required")
        _, objectives, _ = await published_objectives(
            session, actor, institution, group_id, data.version_id
        )
        if data.objective_index not in {index for index, _ in objectives}:
            raise HTTPException(422, "Objective index unavailable")
        if data.activity_id:
            activity = await repo.activity(session, institution, data.activity_id)
            if (
                activity is None
                or activity.group_id != group_id
                or activity.status not in ("published", "closed")
            ):
                raise HTTPException(422, "Published group activity required")
        if data.plan_id:
            plan = await session.scalar(
                select(rag_models.Plan).where(
                    rag_models.Plan.id == data.plan_id,
                    rag_models.Plan.institution_id == institution,
                    rag_models.Plan.group_id == group_id,
                    rag_models.Plan.status == "approved",
                )
            )
            if plan is None:
                raise HTTPException(422, "Approved group plan required")
        query = select(m.CoverageLink).where(
            m.CoverageLink.version_id == data.version_id,
            m.CoverageLink.objective_index == data.objective_index,
            m.CoverageLink.activity_id == data.activity_id,
            m.CoverageLink.plan_id == data.plan_id,
        )
        existing = await session.scalar(query)
        if existing:
            return existing
        link = m.CoverageLink(
            institution_id=institution,
            group_id=group_id,
            version_id=data.version_id,
            objective_index=data.objective_index,
            activity_id=data.activity_id,
            plan_id=data.plan_id,
            linked_by=actor,
        )
        session.add(link)
        await session.flush()
        audit(
            session,
            actor,
            "curriculum.coverage.linked",
            institution_id=institution,
            target_id=link.id,
        )
        return link


async def request_recommendation(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    group_id: uuid.UUID,
    data: s.RecommendationIn,
) -> m.RecommendationJob:
    async with session.begin():
        if not await group_access(session, actor, institution, group_id, write=True):
            raise HTTPException(403, "Teaching assignment required")
        existing = await session.scalar(
            select(m.RecommendationJob).where(
                m.RecommendationJob.owner_id == actor,
                m.RecommendationJob.request_id == data.request_id,
            )
        )
        if existing:
            if existing.group_id != group_id or existing.version_id != data.version_id:
                raise HTTPException(409, "Request identifier already used")
            return existing
        if not get_settings().ai_api_url or not get_settings().ai_chat_model:
            raise HTTPException(503, "AI provider unavailable")
        report = await group_analytics(session, actor, institution, group_id)
        covered = await coverage(session, actor, institution, group_id, data.version_id)
        uncovered = [
            {"index": item.index, "label": item.label}
            for item in covered.items
            if not item.worked
        ]
        if not uncovered:
            raise HTTPException(409, "No uncovered objectives available")
        await rag_service.reserve_usage(session, institution, tokens=4000)
        job = m.RecommendationJob(
            institution_id=institution,
            group_id=group_id,
            version_id=data.version_id,
            owner_id=actor,
            request_id=data.request_id,
            request={
                "language": data.language,
                "objectives": uncovered[:30],
                "summary": {
                    "enrolled": report.enrolled,
                    "assessments": report.assessments,
                    "completed_attempts": report.completed_attempts,
                    "released_results": report.released_results,
                    "average_released_percent": report.average_released_percent,
                    "attendance": report.attendance,
                },
            },
        )
        session.add(job)
        await session.flush()
        audit(
            session,
            actor,
            "educational.recommendation.requested",
            institution_id=institution,
            target_id=job.id,
        )
        return job


async def recommendation(
    session: AsyncSession, actor: uuid.UUID, institution: uuid.UUID, job_id: uuid.UUID
) -> m.RecommendationJob:
    job = await session.scalar(
        select(m.RecommendationJob).where(
            m.RecommendationJob.id == job_id,
            m.RecommendationJob.institution_id == institution,
        )
    )
    if job is None:
        raise HTTPException(404, "Recommendation unavailable")
    if not await group_access(session, actor, institution, job.group_id):
        raise HTTPException(403, "Teaching assignment required")
    return job


async def review_recommendation(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    job_id: uuid.UUID,
    data: s.RecommendationReviewIn,
) -> m.RecommendationJob:
    async with session.begin():
        job = await session.scalar(
            select(m.RecommendationJob)
            .where(
                m.RecommendationJob.id == job_id,
                m.RecommendationJob.institution_id == institution,
            )
            .with_for_update()
        )
        if job is None:
            raise HTTPException(404, "Recommendation unavailable")
        if not await group_access(
            session, actor, institution, job.group_id, write=True
        ):
            raise HTTPException(403, "Teaching assignment required")
        if job.status != "ready" or job.review_status != "pending":
            raise HTTPException(409, "Recommendation is not available for review")
        job.review_status, job.reviewed_by, job.reviewed_at, job.review_note = (
            data.decision,
            actor,
            now_utc(),
            data.note,
        )
        audit(
            session,
            actor,
            "educational.recommendation.reviewed",
            institution_id=institution,
            target_id=job.id,
            reason=data.decision,
        )
        return job


def _provider_tokens(value: dict) -> tuple[int, int]:
    provider = value.get("provider", value)
    if not isinstance(provider, dict):
        return 0, 0
    return (
        int(provider.get("prompt_tokens") or provider.get("input_tokens") or 0),
        int(provider.get("completion_tokens") or provider.get("output_tokens") or 0),
    )


async def operational_usage(
    session: AsyncSession,
    actor: uuid.UUID,
    institution: uuid.UUID,
    since: date,
    until: date,
) -> dict:
    await require_manager(session, actor, institution)
    if since > until or (until - since).days > 90:
        raise HTTPException(422, "Usage range must be at most 90 days")
    usage = (
        await session.scalars(
            select(rag_models.Usage).where(
                rag_models.Usage.institution_id == institution,
                rag_models.Usage.day >= since,
                rag_models.Usage.day <= until,
            )
        )
    ).all()
    today = now_utc().date()
    today_usage = next((item for item in usage if item.day == today), None)
    if today_usage is None:
        today_usage = await session.get(rag_models.Usage, (institution, today))
    chat = (
        await session.scalars(
            select(rag_models.Message)
            .join(
                rag_models.Conversation,
                rag_models.Conversation.id == rag_models.Message.conversation_id,
            )
            .where(
                rag_models.Conversation.institution_id == institution,
                func.date(rag_models.Message.created_at) >= since,
                func.date(rag_models.Message.created_at) <= until,
            )
            .limit(5000)
        )
    ).all()
    generation = (
        await session.scalars(
            select(classroom.GenerationJob)
            .where(
                classroom.GenerationJob.institution_id == institution,
                func.date(classroom.GenerationJob.created_at) >= since,
                func.date(classroom.GenerationJob.created_at) <= until,
            )
            .limit(5000)
        )
    ).all()
    recommendations = (
        await session.scalars(
            select(m.RecommendationJob)
            .where(
                m.RecommendationJob.institution_id == institution,
                func.date(m.RecommendationJob.created_at) >= since,
                func.date(m.RecommendationJob.created_at) <= until,
            )
            .limit(5000)
        )
    ).all()
    jobs = (
        await session.scalars(
            select(rag_models.Job)
            .join(
                rag_models.Version, rag_models.Version.id == rag_models.Job.version_id
            )
            .where(
                rag_models.Version.institution_id == institution,
                func.date(rag_models.Version.created_at) >= since,
                func.date(rag_models.Version.created_at) <= until,
            )
            .limit(5000)
        )
    ).all()
    pairs = [
        _provider_tokens(item.usage) for item in [*chat, *generation, *recommendations]
    ] + [_provider_tokens(job.metrics) for job in jobs]
    input_tokens = sum(pair[0] for pair in pairs)
    output_tokens = sum(pair[1] for pair in pairs)
    settings = get_settings()
    estimated_cost = None
    if (
        settings.ai_input_cost_per_million_usd is not None
        and settings.ai_output_cost_per_million_usd is not None
    ):
        estimated_cost = round(
            float(
                (
                    Decimal(input_tokens) * settings.ai_input_cost_per_million_usd
                    + Decimal(output_tokens) * settings.ai_output_cost_per_million_usd
                )
                / Decimal(1_000_000)
            ),
            4,
        )
    storage_documents = (
        await session.scalar(
            select(func.coalesce(func.sum(rag_models.Version.size), 0)).where(
                rag_models.Version.institution_id == institution
            )
        )
        or 0
    )
    storage_attachments = (
        await session.scalar(
            select(func.coalesce(func.sum(classroom.Attachment.size), 0)).where(
                classroom.Attachment.institution_id == institution
            )
        )
        or 0
    )
    durations = sorted(
        float(job.metrics.get("elapsed_seconds", 0))
        for job in jobs
        if job.metrics.get("elapsed_seconds") is not None
    )
    return {
        "since": since,
        "until": until,
        "provider_requests": len(chat)
        + sum(job.attempts for job in generation)
        + sum(job.attempts for job in recommendations)
        + sum(
            int(job.metrics.get("embedding_requests", 0))
            + int(job.metrics.get("generation_requests", 0))
            for job in jobs
        ),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "reserved_tokens": sum(item.reserved_tokens for item in usage),
        "quota_calls_today": today_usage.calls if today_usage else 0,
        "quota_call_limit": settings.rag_daily_calls,
        "quota_token_limit": settings.rag_daily_tokens,
        "document_jobs": len(jobs),
        "document_failures": sum(job.status == "failed" for job in jobs),
        "generation_failures": sum(job.status == "failed" for job in generation),
        "recommendation_failures": sum(
            job.status == "failed" for job in recommendations
        ),
        "document_processing_p95_seconds": durations[
            min(len(durations) - 1, int(len(durations) * 0.95))
        ]
        if durations
        else None,
        "storage_bytes": storage_documents + storage_attachments,
        "estimated_provider_cost_usd": estimated_cost,
        "cost_basis": "configured_rates"
        if estimated_cost is not None
        else "rates_not_configured",
    }
