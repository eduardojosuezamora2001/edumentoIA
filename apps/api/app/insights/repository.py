import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.attendance.models import AttendanceEntry
from app.classroom.models import Activity, Attempt, Submission
from app.documents_rag.models import Version
from app.insights.models import (
    CoverageLink,
    IncidentReview,
    MonitoringEvent,
    RecommendationJob,
)
from app.students.models import Enrollment, StudentInstitutionRecord
from app.tenancy.models import AuditEvent


async def activity(
    session: AsyncSession, institution: uuid.UUID, activity_id: uuid.UUID
) -> Activity | None:
    return await session.scalar(
        select(Activity).where(
            Activity.id == activity_id, Activity.institution_id == institution
        )
    )


async def attempt(
    session: AsyncSession,
    institution: uuid.UUID,
    attempt_id: uuid.UUID,
    *,
    lock: bool = False,
) -> Attempt | None:
    query = select(Attempt).where(
        Attempt.id == attempt_id, Attempt.institution_id == institution
    )
    if lock:
        query = query.with_for_update()
    return await session.scalar(query)


async def attempts_for_activity(
    session: AsyncSession, institution: uuid.UUID, activity_id: uuid.UUID
) -> list[Attempt]:
    return list(
        (
            await session.scalars(
                select(Attempt)
                .where(
                    Attempt.institution_id == institution,
                    Attempt.activity_id == activity_id,
                )
                .order_by(Attempt.started_at, Attempt.id)
                .limit(500)
            )
        ).all()
    )


async def browser_events(
    session: AsyncSession,
    institution: uuid.UUID,
    attempt_id: uuid.UUID,
    *,
    kind: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 100,
) -> list[MonitoringEvent]:
    query = select(MonitoringEvent).where(
        MonitoringEvent.institution_id == institution,
        MonitoringEvent.attempt_id == attempt_id,
    )
    if kind:
        query = query.where(MonitoringEvent.kind == kind)
    if since:
        query = query.where(MonitoringEvent.observed_at >= since)
    if until:
        query = query.where(MonitoringEvent.observed_at <= until)
    return list(
        (
            await session.scalars(
                query.order_by(
                    MonitoringEvent.observed_at.desc(), MonitoringEvent.id.desc()
                ).limit(limit)
            )
        ).all()
    )


async def server_events(
    session: AsyncSession,
    institution: uuid.UUID,
    attempt_id: uuid.UUID,
    *,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 100,
) -> list[AuditEvent]:
    query = select(AuditEvent).where(
        AuditEvent.institution_id == institution,
        AuditEvent.target_id == attempt_id,
        AuditEvent.action.in_(
            (
                "attempt.started",
                "attempt.submitted",
                "attempt.expired",
                "attempt.results.released",
            )
        ),
    )
    if since:
        query = query.where(AuditEvent.created_at >= since)
    if until:
        query = query.where(AuditEvent.created_at <= until)
    return list(
        (
            await session.scalars(
                query.order_by(AuditEvent.created_at.desc()).limit(limit)
            )
        ).all()
    )


async def event_count_since(
    session: AsyncSession, attempt_id: uuid.UUID, since: datetime
) -> int:
    return (
        await session.scalar(
            select(func.count())
            .select_from(MonitoringEvent)
            .where(
                MonitoringEvent.attempt_id == attempt_id,
                MonitoringEvent.observed_at >= since,
            )
        )
        or 0
    )


async def event_by_client_id(
    session: AsyncSession, attempt_id: uuid.UUID, client_event_id: uuid.UUID
) -> MonitoringEvent | None:
    return await session.scalar(
        select(MonitoringEvent).where(
            MonitoringEvent.attempt_id == attempt_id,
            MonitoringEvent.client_event_id == client_event_id,
        )
    )


async def reviews(
    session: AsyncSession, institution: uuid.UUID, attempt_id: uuid.UUID
) -> list[IncidentReview]:
    return list(
        (
            await session.scalars(
                select(IncidentReview)
                .where(
                    IncidentReview.institution_id == institution,
                    IncidentReview.attempt_id == attempt_id,
                )
                .order_by(IncidentReview.created_at.desc())
                .limit(100)
            )
        ).all()
    )


async def coverage_links(
    session: AsyncSession,
    institution: uuid.UUID,
    group_id: uuid.UUID,
    version_id: uuid.UUID,
) -> list[CoverageLink]:
    return list(
        (
            await session.scalars(
                select(CoverageLink).where(
                    CoverageLink.institution_id == institution,
                    CoverageLink.group_id == group_id,
                    CoverageLink.version_id == version_id,
                )
            )
        ).all()
    )


async def version(
    session: AsyncSession, institution: uuid.UUID, version_id: uuid.UUID
) -> Version | None:
    return await session.scalar(
        select(Version).where(
            Version.id == version_id, Version.institution_id == institution
        )
    )


async def group_activities(
    session: AsyncSession, institution: uuid.UUID, group_id: uuid.UUID
) -> list[Activity]:
    return list(
        (
            await session.scalars(
                select(Activity)
                .where(
                    Activity.institution_id == institution,
                    Activity.group_id == group_id,
                )
                .order_by(Activity.created_at.desc())
                .limit(500)
            )
        ).all()
    )


async def group_attempts(
    session: AsyncSession, institution: uuid.UUID, activity_ids: list[uuid.UUID]
) -> list[Attempt]:
    if not activity_ids:
        return []
    return list(
        (
            await session.scalars(
                select(Attempt)
                .where(
                    Attempt.institution_id == institution,
                    Attempt.activity_id.in_(activity_ids),
                )
                .limit(5000)
            )
        ).all()
    )


async def group_submissions(
    session: AsyncSession, institution: uuid.UUID, activity_ids: list[uuid.UUID]
) -> int:
    if not activity_ids:
        return 0
    return (
        await session.scalar(
            select(func.count())
            .select_from(Submission)
            .where(
                Submission.institution_id == institution,
                Submission.activity_id.in_(activity_ids),
            )
        )
        or 0
    )


async def active_enrollment_count(
    session: AsyncSession, institution: uuid.UUID, group_id: uuid.UUID
) -> int:
    return (
        await session.scalar(
            select(func.count())
            .select_from(Enrollment)
            .where(
                Enrollment.institution_id == institution,
                Enrollment.group_id == group_id,
                Enrollment.status == "active",
            )
        )
        or 0
    )


async def attendance_counts(
    session: AsyncSession, institution: uuid.UUID, group_id: uuid.UUID
) -> dict[str, int]:
    rows = (
        await session.execute(
            select(AttendanceEntry.status, func.count())
            .where(
                AttendanceEntry.institution_id == institution,
                AttendanceEntry.group_id == group_id,
            )
            .group_by(AttendanceEntry.status)
        )
    ).all()
    return {name: count for name, count in rows}


async def display_names(
    session: AsyncSession, institution: uuid.UUID, student_ids: list[uuid.UUID]
) -> dict[uuid.UUID, str]:
    if not student_ids:
        return {}
    rows = (
        await session.execute(
            select(
                StudentInstitutionRecord.linked_user_id,
                StudentInstitutionRecord.display_name,
            ).where(
                StudentInstitutionRecord.institution_id == institution,
                StudentInstitutionRecord.linked_user_id.in_(student_ids),
            )
        )
    ).all()
    return {user_id: name for user_id, name in rows if user_id}


async def recommendations(
    session: AsyncSession, institution: uuid.UUID, group_id: uuid.UUID
) -> list[RecommendationJob]:
    return list(
        (
            await session.scalars(
                select(RecommendationJob)
                .where(
                    RecommendationJob.institution_id == institution,
                    RecommendationJob.group_id == group_id,
                )
                .order_by(RecommendationJob.created_at.desc())
                .limit(50)
            )
        ).all()
    )
