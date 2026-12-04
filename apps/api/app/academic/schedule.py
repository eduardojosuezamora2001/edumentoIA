import uuid
from datetime import date
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select

from app.academic import models as a
from app.academic.service import lock_configuration, require_manager
from app.identity_access.models import InstitutionMembership, Profile
from app.identity_access.policies import require_institution
from app.tenancy.models import Institution
from app.tenancy.repository import audit


class TimeRange(BaseModel):
    start_minute: int = Field(ge=0, lt=1440)
    end_minute: int = Field(gt=0, le=1440)

    @model_validator(mode="after")
    def ordered(self):
        if self.start_minute >= self.end_minute:
            raise ValueError("End must follow start")
        return self


class BlockIn(TimeRange):
    assignment_id: uuid.UUID
    weekday: int = Field(ge=0, le=6)


class TemplateRow(TimeRange):
    id: uuid.UUID
    kind: Literal["class", "break", "lunch", "dismissal"]


class TemplateIn(BaseModel):
    rows: list[TemplateRow] = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def validate_rows(self):
        self.rows.sort(key=lambda row: row.start_minute)
        if len({row.id for row in self.rows}) != len(self.rows) or any(
            left.end_minute > right.start_minute
            for left, right in zip(self.rows, self.rows[1:])
        ):
            raise ValueError("Schedule rows must be unique and must not overlap")
        return self


class BlockOut(BlockIn):
    id: uuid.UUID


class TargetOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID
    subject: str
    code: str
    teacher: str | None
    membership_id: uuid.UUID
    starts_on: date
    ends_on: date
    section_ids: list[uuid.UUID]
    section_labels: list[str] = Field(default_factory=list)


class ScheduleOut(BaseModel):
    targets: list[TargetOut]
    blocks: list[BlockOut]
    rows: list[TemplateRow] = Field(default_factory=list)


async def timetable(session, institution, membership=None, *, include_email=True):
    template = await session.get(a.WeeklyScheduleTemplate, institution)
    grid = (
        [TemplateRow.model_validate(row) for row in template.rows] if template else []
    )
    teacher = a.TeachingAssignment
    query = (
        select(
            teacher.id,
            teacher.group_id,
            teacher.membership_id,
            a.Subject.name,
            a.Group.code,
            func.coalesce(Profile.display_name, Profile.email)
            if include_email
            else Profile.display_name,
            a.Period.starts_on,
            a.Period.ends_on,
        )
        .select_from(teacher)
        .join(a.Group, a.Group.id == teacher.group_id)
        .join(a.Offering, a.Offering.id == a.Group.offering_id)
        .join(a.Period, a.Period.id == a.Offering.period_id)
        .join(a.ProgramSubject, a.ProgramSubject.id == a.Offering.program_subject_id)
        .join(a.Subject, a.Subject.id == a.ProgramSubject.subject_id)
        .join(InstitutionMembership, InstitutionMembership.id == teacher.membership_id)
        .join(Profile, Profile.id == InstitutionMembership.user_id)
        .where(
            teacher.institution_id == institution,
            teacher.status == "active",
            a.Group.status == "active",
            a.Offering.status == "active",
            a.Period.status == "active",
            InstitutionMembership.status == "active",
        )
        .order_by(a.Group.code, a.Subject.name, teacher.id)
    )
    if membership is not None:
        query = query.where(teacher.membership_id == membership)
    rows = (await session.execute(query)).all()
    if not rows:
        return ScheduleOut(targets=[], blocks=[], rows=grid)
    assignments = [row[0] for row in rows]
    links = await session.execute(
        select(a.SectionGroup.group_id, a.SectionGroup.section_id, a.Section.code)
        .join(a.Section, a.Section.id == a.SectionGroup.section_id)
        .where(
            a.SectionGroup.institution_id == institution,
            a.SectionGroup.group_id.in_({row[1] for row in rows}),
        )
    )
    sections = {}
    for group, section, code in links:
        sections.setdefault(group, []).append((section, code))
    blocks = await session.scalars(
        select(a.WeeklyClassBlock)
        .where(a.WeeklyClassBlock.assignment_id.in_(assignments))
        .order_by(a.WeeklyClassBlock.weekday, a.WeeklyClassBlock.start_minute)
    )
    return ScheduleOut(
        targets=[
            TargetOut(
                id=key,
                group_id=group,
                membership_id=member,
                subject=name,
                code=code,
                teacher=email,
                starts_on=start,
                ends_on=end,
                section_ids=[item[0] for item in sections.get(group, [])],
                section_labels=[item[1] for item in sections.get(group, [])],
            )
            for key, group, member, name, code, email, start, end in rows
        ],
        blocks=[
            BlockOut.model_validate(block, from_attributes=True) for block in blocks
        ],
        rows=grid,
    )


async def read_schedule(session, actor, institution, manage):
    if manage:
        await require_manager(session, actor, institution)
        return await timetable(session, institution)
    member = await require_institution(session, actor, institution, "groups:read_own")
    tenant = await session.get(Institution, institution)
    if tenant is None or tenant.status != "active":
        raise HTTPException(409, "Active institution required")
    return await timetable(session, institution, member.id)


def conflicts(data, existing, selected, other):
    return (
        data.weekday == existing.weekday
        and data.start_minute < existing.end_minute
        and existing.start_minute < data.end_minute
        and selected.starts_on <= other.ends_on
        and other.starts_on <= selected.ends_on
        and (
            selected.membership_id == other.membership_id
            or selected.group_id == other.group_id
            or bool(set(selected.section_ids).intersection(other.section_ids))
        )
    )


async def save_block(session, actor, institution, data):
    async with session.begin():
        await require_manager(session, actor, institution)
        await lock_configuration(session, institution)
        schedule = await timetable(session, institution)
        targets = {target.id: target for target in schedule.targets}
        selected = targets.get(data.assignment_id)
        if selected is None:
            raise HTTPException(422, "Active teaching assignment required")
        if schedule.rows and not any(
            row.kind == "class"
            and row.start_minute == data.start_minute
            and row.end_minute == data.end_minute
            for row in schedule.rows
        ):
            raise HTTPException(409, "A configured class slot is required")
        if any(
            conflicts(data, block, selected, targets[block.assignment_id])
            for block in schedule.blocks
        ):
            raise HTTPException(409, "Class time overlaps a teacher or section")
        block = a.WeeklyClassBlock(**data.model_dump())
        session.add(block)
        await session.flush()
        audit(
            session,
            actor,
            "academic.schedule_created",
            institution_id=institution,
            target_id=block.id,
        )
    return block


async def save_template(session, actor, institution, data: TemplateIn):
    async with session.begin():
        await require_manager(session, actor, institution)
        await lock_configuration(session, institution)
        schedule = await timetable(session, institution)
        old_rows = {(row.start_minute, row.end_minute): row for row in schedule.rows}
        new_rows = {row.id: row for row in data.rows}
        targets = {target.id: target for target in schedule.targets}
        proposed = []
        for block in schedule.blocks:
            previous = old_rows.get((block.start_minute, block.end_minute))
            if previous:
                replacement = new_rows.get(previous.id)
                if replacement is None or replacement.kind != "class":
                    raise HTTPException(
                        409, "Remove classes before repurposing this row"
                    )
                block = block.model_copy(
                    update={
                        "start_minute": replacement.start_minute,
                        "end_minute": replacement.end_minute,
                    }
                )
            if any(
                row.kind != "class"
                and block.start_minute < row.end_minute
                and row.start_minute < block.end_minute
                for row in data.rows
            ) or any(
                conflicts(
                    block,
                    other,
                    targets[block.assignment_id],
                    targets[other.assignment_id],
                )
                for other in proposed
            ):
                raise HTTPException(409, "The new template overlaps existing classes")
            proposed.append(block)
        for before, after in zip(schedule.blocks, proposed):
            if before != after:
                stored = await session.get(a.WeeklyClassBlock, after.id)
                stored.start_minute = after.start_minute
                stored.end_minute = after.end_minute
        await session.merge(
            a.WeeklyScheduleTemplate(
                institution_id=institution, rows=data.model_dump(mode="json")["rows"]
            )
        )
        audit(
            session,
            actor,
            "academic.schedule_template_updated",
            institution_id=institution,
        )
    return data


async def remove_block(session, actor, institution, block_id):
    async with session.begin():
        await require_manager(session, actor, institution)
        await lock_configuration(session, institution)
        block = await session.scalar(
            select(a.WeeklyClassBlock)
            .join(
                a.TeachingAssignment,
                a.TeachingAssignment.id == a.WeeklyClassBlock.assignment_id,
            )
            .where(
                a.WeeklyClassBlock.id == block_id,
                a.TeachingAssignment.institution_id == institution,
            )
        )
        if block is None:
            raise HTTPException(404, "Schedule block unavailable")
        await session.delete(block)
        audit(
            session,
            actor,
            "academic.schedule_removed",
            institution_id=institution,
            target_id=block_id,
        )
