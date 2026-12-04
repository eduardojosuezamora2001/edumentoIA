import uuid
from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import case, false, func, or_, select

from app.academic import models as a
from app.academic.service import lock_configuration, scoped_reference
from app.documents_rag import models as m
from app.documents_rag import repository as repo
from app.documents_rag import schemas as s
from app.documents_rag import service
from app.identity_access.models import now_utc
from app.tenancy.repository import audit


@dataclass(frozen=True)
class GroupContext:
    program_id: uuid.UUID
    subject_id: uuid.UUID
    level_id: uuid.UUID | None
    cycle_id: uuid.UUID | None
    offering_id: uuid.UUID
    group_id: uuid.UUID


async def group_context(session, institution, group_id):
    row = (
        await session.execute(
            select(
                a.Offering.program_id,
                a.ProgramSubject.subject_id,
                a.ProgramSubject.level_id,
                a.Level.cycle_id,
                a.Offering.id,
                a.Group.id,
            )
            .select_from(a.Group)
            .join(a.Offering, a.Group.offering_id == a.Offering.id)
            .join(
                a.ProgramSubject, a.Offering.program_subject_id == a.ProgramSubject.id
            )
            .outerjoin(a.Level, a.ProgramSubject.level_id == a.Level.id)
            .where(a.Group.id == group_id, a.Group.institution_id == institution)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(404, "Academic context unavailable")
    return GroupContext(*row)


async def edition_for_update(session, institution, edition_id):
    edition = await session.scalar(
        select(m.CurriculumEdition)
        .where(
            m.CurriculumEdition.institution_id == institution,
            m.CurriculumEdition.id == edition_id,
        )
        .with_for_update()
    )
    if edition is None:
        raise HTTPException(404, "Curriculum edition unavailable")
    return edition


async def create_curriculum(session, actor, institution, data: s.CurriculumIn):
    async with session.begin():
        await service.permit(session, actor, institution, "curriculum:publish")
        await lock_configuration(session, institution)
        exists = await session.scalar(
            select(m.Curriculum.id).where(
                m.Curriculum.institution_id == institution,
                m.Curriculum.code == data.code,
            )
        )
        if exists:
            raise HTTPException(409, "Curriculum code already exists")
        item = m.Curriculum(institution_id=institution, **data.model_dump())
        session.add(item)
        await session.flush()
        audit(
            session,
            actor,
            "curriculum.catalog.created",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def verify_edition_sources(session, actor, institution, version_ids, kind):
    await service.verify_versions(session, actor, institution, list(version_ids))
    source_scopes = set(
        (
            await session.scalars(
                select(m.Document.scope)
                .join(m.Version, m.Version.document_id == m.Document.id)
                .where(m.Version.id.in_(version_ids))
            )
        ).all()
    )
    if "personal" in source_scopes or (
        kind == "institutional_plan" and source_scopes != {"institutional"}
    ):
        raise HTTPException(422, "Incompatible document scope for this curriculum")


async def create_edition(session, actor, institution, curriculum_id, data: s.EditionIn):
    async with session.begin():
        await service.permit(session, actor, institution, "curriculum:publish")
        await lock_configuration(session, institution)
        item = await scoped_reference(session, m.Curriculum, institution, curriculum_id)
        source_ids = {scope.version_id for scope in data.scopes}
        await verify_edition_sources(session, actor, institution, source_ids, item.kind)
        scopes = [
            (scope, scope.model_dump(exclude={"layer", "quote"}))
            for scope in data.scopes
        ]
        if len({scope.model_dump_json() for scope in data.scopes}) != len(scopes):
            raise HTTPException(422, "Duplicate scope")
        chunks = {
            chunk.id: chunk
            for chunk in (
                await session.scalars(
                    select(m.Chunk).where(
                        m.Chunk.id.in_({scope.chunk_id for scope in data.scopes})
                    )
                )
            ).all()
        }
        validated = set()
        for scope, _ in scopes:
            chunk = chunks.get(scope.chunk_id)
            if (
                not chunk
                or chunk.version_id != scope.version_id
                or scope.quote not in chunk.text
            ):
                raise HTTPException(422, "Scope evidence must match its source")
            if scope.program_id not in validated:
                await scoped_reference(
                    session, a.Program, institution, scope.program_id
                )
                validated.add(scope.program_id)
            if scope.subject_id is not None:
                await scoped_reference(
                    session, a.Subject, institution, scope.subject_id
                )
            if scope.level_id is not None:
                level = await scoped_reference(
                    session, a.Level, institution, scope.level_id
                )
                if level.program_id != scope.program_id:
                    raise HTTPException(422, "Scope level does not belong to program")
            if scope.cycle_id is not None:
                cycle = await scoped_reference(
                    session, a.Cycle, institution, scope.cycle_id
                )
                if cycle.program_id != scope.program_id:
                    raise HTTPException(422, "Scope cycle does not belong to program")
        number = await session.scalar(
            select(func.max(m.CurriculumEdition.number)).where(
                m.CurriculumEdition.curriculum_id == item.id
            )
        )
        edition = m.CurriculumEdition(
            institution_id=institution, curriculum_id=item.id, number=(number or 0) + 1
        )
        session.add(edition)
        await session.flush()
        session.add_all(
            [
                m.CurriculumSource(
                    institution_id=institution,
                    edition_id=edition.id,
                    version_id=version_id,
                )
                for version_id in source_ids
            ]
        )
        await session.flush()
        for scope, values in scopes:
            session.add(
                m.CurriculumScope(
                    institution_id=institution,
                    edition_id=edition.id,
                    evidence=scope.quote,
                    **values,
                )
            )
        audit(
            session,
            actor,
            "curriculum.edition.classified",
            institution_id=institution,
            target_id=edition.id,
        )
    return edition


async def publish_edition(session, actor, institution, edition_id):
    async with session.begin():
        await service.permit(session, actor, institution, "curriculum:publish")
        edition = await edition_for_update(session, institution, edition_id)
        if edition.published_at:
            raise HTTPException(409, "Curriculum edition already published")
        item = await session.get(m.Curriculum, edition.curriculum_id)
        source_ids = (
            await session.scalars(
                select(m.CurriculumSource.version_id).where(
                    m.CurriculumSource.edition_id == edition.id,
                    m.CurriculumSource.institution_id == institution,
                )
            )
        ).all()
        await verify_edition_sources(session, actor, institution, source_ids, item.kind)
        edition.published_at = now_utc()
        edition.published_by = actor
        audit(
            session,
            actor,
            "curriculum.edition.published",
            institution_id=institution,
            target_id=edition.id,
        )
    return edition


async def assign_edition(session, actor, institution, data: s.CurriculumAssignmentIn):
    async with session.begin():
        await service.permit(session, actor, institution, "curriculum:publish")
        await lock_configuration(session, institution)
        edition = await edition_for_update(session, institution, data.edition_id)
        if not edition.published_at:
            raise HTTPException(409, "Published curriculum edition required")
        await scoped_reference(session, a.Program, institution, data.program_id)
        if data.level_id:
            level = await scoped_reference(session, a.Level, institution, data.level_id)
            if level.program_id != data.program_id:
                raise HTTPException(422, "Assignment level does not belong to program")
        if data.subject_id:
            await scoped_reference(session, a.Subject, institution, data.subject_id)
        offering_id = data.offering_id
        if data.group_id:
            context = await group_context(session, institution, data.group_id)
            if offering_id and offering_id != context.offering_id:
                raise HTTPException(422, "Assignment offering does not belong to group")
            offering_id = context.offering_id
        if offering_id:
            offering = await scoped_reference(
                session, a.Offering, institution, offering_id
            )
            link = await session.get(a.ProgramSubject, offering.program_subject_id)
            if (
                offering.program_id != data.program_id
                or data.level_id not in (None, link.level_id)
                or data.subject_id not in (None, link.subject_id)
            ):
                raise HTTPException(422, "Assignment does not match offering")
        assignment = m.CurriculumAssignment(
            institution_id=institution, assigned_by=actor, **data.model_dump()
        )
        session.add(assignment)
        await session.flush()
        audit(
            session,
            actor,
            "curriculum.edition.assigned",
            institution_id=institution,
            target_id=assignment.id,
        )
    return assignment


def applicable_scopes(institution, context: GroupContext, edition_ids):
    scope = m.CurriculumScope
    return select(scope.chunk_id).where(
        scope.institution_id == institution,
        scope.edition_id.in_(edition_ids),
        scope.program_id == context.program_id,
        or_(scope.subject_id == context.subject_id, scope.subject_id.is_(None)),
        or_(
            scope.level_id == context.level_id if context.level_id else false(),
            scope.cycle_id == context.cycle_id if context.cycle_id else false(),
            scope.level_id.is_(None) & scope.cycle_id.is_(None),
        ),
    )


async def resolve_editions(session, institution, context, *, as_of=None):
    assignment = m.CurriculumAssignment
    today = as_of or now_utc().date()
    priority = case(
        (assignment.group_id.is_not(None), 5),
        (assignment.offering_id.is_not(None), 4),
        (assignment.level_id.is_not(None) & assignment.subject_id.is_not(None), 3),
        (or_(assignment.level_id.is_not(None), assignment.subject_id.is_not(None)), 2),
        else_=1,
    )
    rows = (
        await session.execute(
            select(m.Curriculum.kind, assignment.edition_id, priority)
            .join(m.CurriculumEdition, assignment.edition_id == m.CurriculumEdition.id)
            .join(m.Curriculum, m.CurriculumEdition.curriculum_id == m.Curriculum.id)
            .where(
                assignment.institution_id == institution,
                assignment.program_id == context.program_id,
                or_(
                    assignment.subject_id == context.subject_id,
                    assignment.subject_id.is_(None),
                ),
                or_(
                    assignment.level_id == context.level_id,
                    assignment.level_id.is_(None),
                ),
                or_(
                    assignment.offering_id == context.offering_id,
                    assignment.offering_id.is_(None),
                ),
                or_(
                    assignment.group_id == context.group_id,
                    assignment.group_id.is_(None),
                ),
                assignment.starts_on <= today,
                or_(assignment.ends_on.is_(None), assignment.ends_on > today),
                m.CurriculumEdition.published_at.is_not(None),
            )
            .order_by(priority.desc())
        )
    ).all()
    selected = {}
    for kind, edition_id, rank in rows:
        existing = selected.setdefault(kind, (edition_id, rank))
        if existing[1] == rank and existing[0] != edition_id:
            raise HTTPException(409, "Conflicting curriculum assignments")
    return {edition for edition, _ in selected.values()}


async def resolve_context(session, actor, institution, group_id):
    await service.permit(session, actor, institution)
    await service.teacher_group(session, actor, institution, group_id)
    context = await group_context(session, institution, group_id)
    editions = await resolve_editions(session, institution, context)
    return context, editions


async def contextual_sources(session, actor, institution, group_id, requested):
    context, editions = await resolve_context(session, actor, institution, group_id)
    eligible_chunks = applicable_scopes(institution, context, editions)
    available = set(
        (
            await session.scalars(
                repo.readable_versions(institution, actor).where(
                    m.Version.id.in_(
                        select(m.Chunk.version_id).where(
                            m.Chunk.id.in_(eligible_chunks)
                        )
                    )
                )
            )
        ).all()
    )
    if requested and not set(requested).issubset(available):
        raise HTTPException(
            404, "Curriculum source does not match the teaching context"
        )
    return context, editions, set(requested) if requested else available


async def references(session, actor, institution, group_id):
    context, editions = await resolve_context(session, actor, institution, group_id)
    return (
        (
            await session.execute(
                select(
                    m.CurriculumEdition.id.label("edition_id"),
                    m.CurriculumEdition.number.label("edition_number"),
                    m.Curriculum.kind,
                    m.Curriculum.title,
                    m.CurriculumEdition.published_at,
                    m.Version.id.label("version_id"),
                    m.Version.number.label("version_number"),
                    m.Document.id.label("document_id"),
                    m.Document.title.label("document_title"),
                    m.Document.scope,
                    m.Document.provenance,
                    m.Document.license,
                )
                .select_from(m.CurriculumSource)
                .join(
                    m.CurriculumEdition,
                    m.CurriculumEdition.id == m.CurriculumSource.edition_id,
                )
                .join(
                    m.Curriculum, m.Curriculum.id == m.CurriculumEdition.curriculum_id
                )
                .join(m.Version, m.Version.id == m.CurriculumSource.version_id)
                .join(m.Document, m.Document.id == m.Version.document_id)
                .where(
                    m.CurriculumSource.edition_id.in_(editions),
                    m.Version.id.in_(repo.readable_versions(institution, actor)),
                    m.Version.id.in_(
                        select(m.Chunk.version_id).where(
                            m.Chunk.id.in_(
                                applicable_scopes(
                                    institution,
                                    context,
                                    select(m.CurriculumSource.edition_id).correlate(
                                        m.CurriculumSource
                                    ),
                                )
                            )
                        )
                    ),
                )
            )
        )
        .mappings()
        .all()
    )
