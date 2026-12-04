from fastapi import HTTPException
from sqlalchemy import select

from app.documents_rag import curriculum, service
from app.documents_rag import models as m
from app.documents_rag import schemas as s
from app.identity_access.models import now_utc
from app.tenancy.repository import audit


async def apply_plan(session, actor, institution, plan_id, data: s.PlanApplicationIn):
    async with session.begin():
        await service.permit(session, actor, institution)
        plan = await session.scalar(
            select(m.Plan)
            .where(
                m.Plan.id == plan_id,
                m.Plan.owner_id == actor,
                m.Plan.institution_id == institution,
            )
            .with_for_update()
        )
        if not plan:
            raise HTTPException(404, "Plan unavailable")
        if plan.status != "approved" or plan.revision != data.plan_revision:
            raise HTTPException(409, "Current approved plan revision required")
        await service.teacher_group(session, actor, institution, plan.group_id)
        await service.teacher_group(session, actor, institution, data.group_id)
        source = await curriculum.group_context(session, institution, plan.group_id)
        target = await curriculum.group_context(session, institution, data.group_id)
        if (source.program_id, source.subject_id, source.level_id) != (
            target.program_id,
            target.subject_id,
            target.level_id,
        ):
            raise HTTPException(422, "Groups must share program, subject and level")
        application = await session.scalar(
            select(m.PlanApplication).where(
                m.PlanApplication.plan_id == plan.id,
                m.PlanApplication.group_id == data.group_id,
                m.PlanApplication.plan_revision == data.plan_revision,
            )
        )
        if application:
            return application
        application = m.PlanApplication(
            plan_id=plan.id,
            plan_revision=plan.revision,
            institution_id=institution,
            group_id=data.group_id,
        )
        session.add(application)
        await session.flush()
        audit(
            session,
            actor,
            "lesson_plan.applied",
            institution_id=institution,
            target_id=application.id,
        )
    return application


async def applications(session, actor, institution, group):
    await service.permit(session, actor, institution)
    await service.teacher_group(session, actor, institution, group)
    return (
        await session.scalars(
            select(m.PlanApplication)
            .join(m.Plan, m.Plan.id == m.PlanApplication.plan_id)
            .where(
                m.PlanApplication.institution_id == institution,
                m.PlanApplication.group_id == group,
                m.Plan.owner_id == actor,
            )
            .order_by(m.PlanApplication.updated_at.desc())
            .limit(100)
        )
    ).all()


async def report_progress(
    session, actor, institution, application_id, data: s.PlanProgressIn
):
    async with session.begin():
        await service.permit(session, actor, institution)
        entry = await session.scalar(
            select(m.PlanApplication)
            .join(m.Plan, m.Plan.id == m.PlanApplication.plan_id)
            .where(
                m.PlanApplication.institution_id == institution,
                m.PlanApplication.id == application_id,
                m.Plan.owner_id == actor,
            )
            .with_for_update(of=m.PlanApplication)
        )
        if not entry:
            raise HTTPException(404, "Plan application unavailable")
        await service.teacher_group(session, actor, institution, entry.group_id)
        if entry.revision != data.revision:
            raise HTTPException(409, "Stale progress revision")
        entry.revision += 1
        entry.progress, entry.notes = data.progress, data.notes
        entry.updated_at = now_utc()
        audit(
            session,
            actor,
            "lesson_plan.progress.updated",
            institution_id=institution,
            target_id=entry.id,
        )
    return entry
