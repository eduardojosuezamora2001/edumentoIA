"""Opt-in retention for unreviewed browser signals; human reviews remain intact."""

from datetime import timedelta

from sqlalchemy import delete, select

from app.core.config import get_settings
from app.identity_access.models import now_utc
from app.insights.models import IncidentReview, MonitoringEvent


async def prune_unreviewed_events(factory) -> int:
    days = get_settings().monitoring_event_retention_days
    if days is None:
        return 0
    cutoff = now_utc() - timedelta(days=days)
    async with factory.begin() as session:
        reviewed = (
            select(IncidentReview.id)
            .where(IncidentReview.event_id == MonitoringEvent.id)
            .exists()
        )
        ids = list(
            (
                await session.scalars(
                    select(MonitoringEvent.id)
                    .where(MonitoringEvent.observed_at < cutoff, ~reviewed)
                    .order_by(MonitoringEvent.observed_at)
                    .with_for_update(skip_locked=True)
                    .limit(500)
                )
            ).all()
        )
        if ids:
            await session.execute(
                delete(MonitoringEvent).where(MonitoringEvent.id.in_(ids))
            )
        return len(ids)
