import asyncio
import importlib.util
import io
import json
import uuid
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.academic import models as a
from app.classroom import generation, generation_worker
from app.classroom import schemas as cs
from app.classroom import service as classroom_service
from app.classroom.router import router as classroom_router
from app.core.config import get_settings
from app.core.database import Base, get_session
from app.documents_rag import curriculum, plans, service, storage, worker
from app.documents_rag import models as m
from app.documents_rag import schemas as s
from app.documents_rag.pdf import chunk_pages, extract
from app.documents_rag.providers import get_provider
from app.documents_rag.router import router
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    PlatformMembership,
    PlatformMembershipRole,
    Profile,
    Role,
    RolePermission,
    now_utc,
)
from app.tenancy.models import GoverningOrganization, Institution

FACT = "The network unit teaches safe network design and access control."
CONTEXT_TABLES = {
    "academic_curricula",
    "academic_curriculum_editions",
    "academic_curriculum_sources",
    "academic_curriculum_scopes",
    "academic_curriculum_assignments",
    "lesson_plan_applications",
}
DOCUMENT_TABLES = {
    model.__tablename__
    for model in (
        m.Document,
        m.Version,
        m.Job,
        m.Chunk,
        m.Adoption,
        m.Conversation,
        m.Message,
        m.Plan,
        m.PlanRevision,
        m.Usage,
    )
}
CLASSROOM_TABLES = {
    "question_versions",
    "classroom_activities",
    "classroom_participants",
    "activity_revisions",
    "activity_submissions",
    "assessment_attempts",
    "classroom_attachments",
    "question_generation_jobs",
}
PHASE4_TABLES = {
    "students",
    "student_credentials",
    "student_institution_records",
    "student_institution_transfers",
    "student_conduct_reports",
    "enrollment_activations",
    "enrollments",
    "section_memberships",
    "section_enrollment_origins",
    "group_enrollment_transfers",
    "student_guardian_links",
    "student_record_revisions",
    "class_sessions",
    "attendance_entries",
    "attendance_revisions",
    "attendance_justifications",
    "grade_schemes",
    "grade_categories",
    "grade_items",
    "grade_entries",
    "grade_revisions",
    "gradebook_closures",
    "grade_rectifications",
}
PHASE5_TABLES = {
    "exam_monitoring_events",
    "exam_incident_reviews",
    "curriculum_coverage_links",
    "educational_recommendation_jobs",
}


def make_pdf():
    writer = PdfWriter()
    for _ in range(2):
        page = writer.add_blank_page(width=612, height=792)
        font = writer._add_object(
            DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }
            )
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 10 Tf 20 700 Td ({FACT}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    result = io.BytesIO()
    writer.write(result)
    return result.getvalue()


class FakeProvider:
    """Deterministic test adapter; never registered in application configuration."""

    calls = 0

    async def embed(self, texts):
        return [
            [
                float(index == (1 if "absent" in value else 0))
                for index in range(m.DIMENSIONS)
            ]
            for value in texts
        ]

    async def generate(self, system, user):
        self.calls += 1
        data = json.loads(user)
        if isinstance(data, list):
            return {
                "items": [
                    {
                        "kind": "content",
                        "label": "Safe network design",
                        "chunk_id": data[0]["chunk_id"],
                        "quote": data[0]["text"],
                    }
                ]
            }, {"total_tokens": 10}
        if "configuration" in data:
            config = data["configuration"]
            excerpt = data["excerpts"][0]
            return {
                "questions": [
                    {
                        "content": {
                            "kind": config["kind"],
                            "difficulty": config["difficulty"],
                            "prompt": "What does this network unit cover?",
                            "points": "1",
                            "options": [
                                {"id": "a", "text": "Safe network design"},
                                {"id": "b", "text": "A different topic"},
                            ],
                            "expected": ["a"],
                            "feedback": "Review source evidence",
                        },
                        "citations": [
                            {"chunk_id": excerpt["chunk_id"], "quote": excerpt["text"]}
                        ],
                    }
                    for _ in range(config["count"])
                ]
            }, {"total_tokens": 10}
        excerpt = data["excerpts"][0]
        return {
            "supported": True,
            "answer": "A source-supported draft.",
            "citations": [{"chunk_id": excerpt["chunk_id"], "quote": excerpt["text"]}],
        }, {"total_tokens": 10}


def test_pdf_extraction_preserves_pages_and_chunk_limits(tmp_path):
    source = tmp_path / "curriculum.pdf"
    source.write_bytes(make_pdf())
    pages = extract(str(source), 10)
    chunks = chunk_pages(pages)
    assert len(pages) == 2
    assert {chunk["page"] for chunk in chunks} == {1, 2}
    assert all(FACT in chunk["text"] and len(chunk["text"]) <= 2000 for chunk in chunks)
    with pytest.raises(ValueError, match="page_limit"):
        extract(str(source), 1)
    with pytest.raises(ValueError, match="ocr_required"):
        chunk_pages([{"page": 1, "text": ""}])


def test_hallucinated_citations_are_rejected():
    chunk = SimpleNamespace(
        id=uuid.uuid4(), version_id=uuid.uuid4(), page=7, section="Unit", text=FACT
    )
    good = s.CitationIn(chunk_id=chunk.id, quote=FACT)
    assert service.checked_citations([good], [chunk])[0]["page"] == 7
    for bad in (
        s.CitationIn(chunk_id=uuid.uuid4(), quote=FACT),
        s.CitationIn(chunk_id=chunk.id, quote="Invented official rule"),
    ):
        with pytest.raises(HTTPException):
            service.checked_citations([bad], [chunk])


def test_chunking_keeps_section_boundaries_and_limits():
    chunks = chunk_pages(
        [
            {
                "page": 1,
                "text": "FIRST UNIT:\n\n"
                + "x" * 200
                + "\n\n"
                + "y" * 5000
                + "\n\nSECOND UNIT:\n\nA new section.",
            }
        ]
    )
    assert all(len(chunk["text"]) <= 2000 and chunk["page"] == 1 for chunk in chunks)
    assert chunks[0]["section"] == "FIRST UNIT:"
    assert chunks[-1]["section"] == "SECOND UNIT:"


def test_unconfigured_provider_fails_without_a_fake_fallback(monkeypatch):
    from app.documents_rag.providers import CompatibleProvider

    settings = get_settings()
    monkeypatch.setattr(settings, "ai_api_url", None)
    monkeypatch.setattr(settings, "ai_embedding_api_url", None)
    with pytest.raises(HTTPException) as failure:
        asyncio.run(CompatibleProvider().embed([FACT]))
    assert failure.value.status_code == 503


def test_chat_and_embeddings_use_separate_provider_credentials(monkeypatch):
    import httpx
    from pydantic import SecretStr

    from app.documents_rag.providers import CompatibleProvider

    settings = get_settings()
    for name, value in {
        "ai_api_url": "https://chat.example.test",
        "ai_api_key": SecretStr("test-chat-token"),
        "ai_embedding_api_url": "https://vectors.example.test/v1",
        "ai_embedding_api_key": SecretStr("test-vector-token"),
        "ai_chat_model": "test-chat",
        "ai_embedding_model": "test-vector",
    }.items():
        monkeypatch.setattr(settings, name, value)
    requests = []

    def handle(request):
        requests.append(request)
        if request.url.path.endswith("/embeddings"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"index": 0, "embedding": [1.0] + [0.0] * (m.DIMENSIONS - 1)}
                    ]
                },
            )
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"answer":"test"}'}}]}
        )

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs),
    )

    async def scenario():
        provider = CompatibleProvider()
        assert len((await provider.embed([FACT]))[0]) == m.DIMENSIONS
        assert (await provider.generate("Return JSON", FACT))[0] == {"answer": "test"}

    asyncio.run(scenario())
    assert requests[0].url.host == "vectors.example.test"
    assert requests[0].headers["Authorization"] == "Bearer test-vector-token"
    assert requests[1].url.host == "chat.example.test"
    assert requests[1].headers["Authorization"] == "Bearer test-chat-token"


def test_supabase_ingestion_publication_rag_and_plans(monkeypatch):
    settings = get_settings()
    if not settings.database_url or settings.app_env not in ("local", "test"):
        pytest.skip("Requires authorized Supabase PostgreSQL test connection")
    monkeypatch.setattr(settings, "ai_embedding_model", "test-vector")
    monkeypatch.setattr(settings, "ai_chat_model", "test-chat")
    upload = AsyncMock()
    monkeypatch.setattr(storage, "upload", upload)
    monkeypatch.setattr(storage, "download", AsyncMock(return_value=make_pdf()))

    async def scenario():
        engine = create_async_engine(settings.database_url)
        schema = "rag_test_" + uuid.uuid4().hex
        try:
            async with engine.connect() as connection:
                transaction = await connection.begin()
                try:
                    await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                    scoped = await connection.execution_options(
                        schema_translate_map={None: schema}
                    )
                    baseline = [
                        table
                        for table in Base.metadata.sorted_tables
                        if table.schema is None
                        and table.name
                        not in DOCUMENT_TABLES
                        | CLASSROOM_TABLES
                        | PHASE4_TABLES
                        | PHASE5_TABLES
                        | {
                            "organization_academic_references",
                            "catalog_classrooms",
                            "institution_circuit_assignments",
                            "mep_territorial_proposals",
                        }
                        and table.name not in CONTEXT_TABLES
                    ]
                    await scoped.run_sync(
                        lambda sync: Base.metadata.create_all(sync, tables=baseline)
                    )
                    await connection.execute(
                        text(
                            f'SET LOCAL search_path TO "{schema}", extensions, pg_catalog'
                        )
                    )

                    def migrate(sync, downgrade=False):
                        names = [
                            "97815df9815c_curriculum_rag.py",
                            "080235effdd6_classroom_assessments.py",
                            "c34e2901ab67_question_generation_jobs.py",
                        ]
                        if not downgrade:
                            names.extend(
                                (
                                    "e961a3f4c2b7_curriculum_scopes.py",
                                    "04e8fd29c6b1_scope_review_jobs.py",
                                )
                            )
                        else:
                            for table in reversed(Base.metadata.sorted_tables):
                                if table.name in CONTEXT_TABLES:
                                    sync.exec_driver_sql(f"DROP TABLE {table.name}")
                        for name in reversed(names) if downgrade else names:
                            spec = importlib.util.spec_from_file_location(
                                "test_migration",
                                Path(__file__).resolve().parents[1]
                                / "alembic/versions"
                                / name,
                            )
                            module = importlib.util.module_from_spec(spec)
                            spec.loader.exec_module(module)
                            with Operations.context(MigrationContext.configure(sync)):
                                if name.startswith("e961"):
                                    sync.exec_driver_sql(
                                        "ALTER TABLE lesson_plans ADD UNIQUE (id, institution_id)"
                                    )
                                module.downgrade() if downgrade else module.upgrade()

                    await scoped.run_sync(migrate)
                    security = (
                        await connection.execute(
                            text(
                                "SELECT c.relrowsecurity, has_table_privilege('authenticated', c.oid, 'SELECT') "
                                "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                                "WHERE n.nspname=:schema AND c.relname='document_chunks'"
                            ),
                            {"schema": schema},
                        )
                    ).one()
                    assert security[0] is True and security[1] is False
                    factory = async_sessionmaker(
                        scoped,
                        expire_on_commit=False,
                        join_transaction_mode="create_savepoint",
                    )
                    teacher, teacher2, admin, outsider = [
                        uuid.uuid4() for _ in range(4)
                    ]
                    institution, other = uuid.uuid4(), uuid.uuid4()
                    async with factory.begin() as session:
                        for actor in (teacher, teacher2, admin, outsider):
                            session.add(
                                Profile(id=actor, email=f"{actor}@example.test")
                            )
                        await session.flush()
                        organization = GoverningOrganization(
                            name="Fictional test authority",
                            organization_type="OTHER",
                            evidence_ref="Synthetic test evidence",
                            status="active",
                        )
                        session.add(organization)
                        await session.flush()
                        for identifier in (institution, other):
                            session.add(
                                Institution(
                                    id=identifier,
                                    governing_organization_id=organization.id,
                                    name="Synthetic curriculum test",
                                    institution_type="test",
                                    creation_key=uuid.uuid4(),
                                    created_by=admin,
                                    status="active",
                                )
                            )
                        await session.flush()
                        roles = {}
                        for name in ("teacher", "administrator"):
                            role = Role(scope_type="institution", name=name)
                            session.add(role)
                            await session.flush()
                            roles[name] = role.id
                            for permission in (
                                "curriculum:read",
                                "curriculum:upload",
                                "groups:read_own",
                                "classroom:teach",
                            ) + (
                                ("curriculum:publish",)
                                if name == "administrator"
                                else ()
                            ):
                                session.add(
                                    RolePermission(
                                        role_id=role.id, permission=permission
                                    )
                                )
                        members = {}
                        for actor in (teacher, teacher2, admin, outsider):
                            member = InstitutionMembership(
                                institution_id=other
                                if actor == outsider
                                else institution,
                                user_id=actor,
                            )
                            session.add(member)
                            await session.flush()
                            members[actor] = member.id
                            session.add(
                                InstitutionMembershipRole(
                                    membership_id=member.id,
                                    role_id=roles[
                                        "administrator"
                                        if actor in (admin, outsider)
                                        else "teacher"
                                    ],
                                )
                            )
                        campus = a.Campus(
                            institution_id=institution, code="RAG", name="Test"
                        )
                        program = a.Program(
                            institution_id=institution,
                            code="RAG",
                            name="Test",
                            kind="independent",
                            modality="test",
                            duration_unit="hour",
                            duration_value=1,
                        )
                        subject = a.Subject(
                            institution_id=institution, code="RAG", name="Test"
                        )
                        session.add_all([campus, program, subject])
                        await session.flush()
                        cycle = a.Cycle(
                            institution_id=institution,
                            program_id=program.id,
                            name="Cycle",
                            position=1,
                        )
                        session.add(cycle)
                        await session.flush()
                        level = a.Level(
                            institution_id=institution,
                            program_id=program.id,
                            name="Test",
                            position=1,
                            cycle_id=cycle.id,
                        )
                        other_level = a.Level(
                            institution_id=institution,
                            program_id=program.id,
                            name="Second",
                            position=2,
                            cycle_id=cycle.id,
                        )
                        period = a.Period(
                            institution_id=institution,
                            program_id=program.id,
                            name="Test",
                            starts_on=now_utc().date(),
                            ends_on=(now_utc() + timedelta(days=10)).date(),
                        )
                        session.add_all([level, other_level, period])
                        await session.flush()
                        link = a.ProgramSubject(
                            institution_id=institution,
                            program_id=program.id,
                            level_id=level.id,
                            subject_id=subject.id,
                        )
                        session.add(link)
                        await session.flush()
                        offering = a.Offering(
                            institution_id=institution,
                            program_id=program.id,
                            program_subject_id=link.id,
                            period_id=period.id,
                        )
                        session.add(offering)
                        await session.flush()
                        group = a.Group(
                            institution_id=institution,
                            campus_id=campus.id,
                            offering_id=offering.id,
                            code="RAG",
                            capacity=20,
                            status="active",
                        )
                        peer = a.Group(
                            institution_id=institution,
                            campus_id=campus.id,
                            offering_id=offering.id,
                            code="RAG-B",
                            capacity=20,
                            status="active",
                        )
                        session.add_all([group, peer])
                        await session.flush()
                        for actor in (teacher, teacher2):
                            session.add(
                                a.TeachingAssignment(
                                    institution_id=institution,
                                    group_id=group.id,
                                    membership_id=members[actor],
                                    assigned_by=admin,
                                )
                            )
                        session.add(
                            a.TeachingAssignment(
                                institution_id=institution,
                                group_id=peer.id,
                                membership_id=members[teacher],
                                assigned_by=admin,
                            )
                        )
                        official_role = Role(
                            scope_type="platform", name="normative_publisher"
                        )
                        session.add(official_role)
                        await session.flush()
                        platform_member = PlatformMembership(
                            user_id=admin, verified_at=now_utc()
                        )
                        session.add(platform_member)
                        await session.flush()
                        session.add_all(
                            [
                                RolePermission(
                                    role_id=official_role.id,
                                    permission="regulations:publish",
                                ),
                                PlatformMembershipRole(
                                    membership_id=platform_member.id,
                                    role_id=official_role.id,
                                ),
                            ]
                        )
                    async with factory() as session:
                        document = await service.create_document(
                            session,
                            teacher,
                            institution,
                            s.DocumentIn(
                                title="Network curriculum",
                                provenance="Synthetic source",
                                license="Test reuse allowed",
                                subject_id=subject.id,
                            ),
                        )
                    async with factory() as session:
                        version = await service.upload_version(
                            session, teacher, institution, document.id, make_pdf()
                        )
                    async with factory() as session:
                        duplicate = await service.upload_version(
                            session, teacher, institution, document.id, make_pdf()
                        )
                    assert duplicate.id == version.id and upload.await_count == 1
                    claimed = await worker.claim(factory)
                    assert claimed and await worker.claim(factory) is None
                    provider = FakeProvider()
                    await worker.run_job(factory, claimed, provider)
                    async with factory() as session:
                        ready = await session.get(m.Version, version.id)
                        job = await session.scalar(
                            select(m.Job).where(m.Job.version_id == version.id)
                        )
                        assert ready.status == "awaiting_review", job.error_code
                        assert ready.pages == 2 and job.progress == 100
                        assert job.metrics["pages"] == 2 and job.metrics["chunks"] == 2
                        proposal = s.Proposal.model_validate(ready.proposal)
                    async with factory() as session:
                        with pytest.raises(HTTPException):
                            await service.publish(
                                session, teacher, institution, version.id
                            )
                    async with factory() as session:
                        await service.review(
                            session,
                            admin,
                            institution,
                            version.id,
                            s.ReviewIn(
                                revision=0, decision="approve", proposal=proposal
                            ),
                        )
                    async with factory() as session:
                        await service.publish(session, admin, institution, version.id)
                    async with factory() as session:
                        assert (
                            await service.queue_scope_review(
                                session, admin, institution, version.id
                            )
                        )["status"] == "queued"
                    claimed_scope = await worker.claim(factory)
                    assert claimed_scope
                    await worker.run_job(factory, claimed_scope)
                    async with factory() as session:
                        scope_job = await session.scalar(
                            select(m.Job).where(m.Job.version_id == version.id)
                        )
                        assert scope_job.metrics["scope_review"]["chunks"] == 2
                        assert (
                            scope_job.metrics["scope_review"]["embedding_requests"] == 0
                        )
                        assert (
                            await session.get(m.Version, version.id)
                        ).status == "published"
                    async with factory() as session:
                        catalog = await curriculum.create_curriculum(
                            session,
                            admin,
                            institution,
                            s.CurriculumIn(code="RAG", title="Network curriculum"),
                        )
                    async with factory.begin() as session:
                        shared_excerpt, second_excerpt, unclassified = [
                            m.Chunk(
                                version_id=version.id,
                                ordinal=index + 100,
                                page=2,
                                section=label,
                                text=label,
                                model="test-vector",
                                embedding=[1.0] + [0.0] * (m.DIMENSIONS - 1),
                            )
                            for index, label in enumerate(
                                (
                                    "Material común de I Ciclo",
                                    "Contenido exclusivo de segundo",
                                    "Alcance desconocido",
                                )
                            )
                        ]
                        session.add_all([shared_excerpt, second_excerpt, unclassified])
                    async with factory() as session:
                        edition = await curriculum.create_edition(
                            session,
                            admin,
                            institution,
                            catalog.id,
                            s.EditionIn(
                                scopes=[
                                    s.ScopeIn(
                                        chunk_id=item.chunk_id,
                                        quote=item.quote,
                                        version_id=version.id,
                                        program_id=program.id,
                                        level_id=level.id,
                                        subject_id=subject.id,
                                        layer="level",
                                        basis="explicit",
                                    )
                                    for item in proposal.items
                                ]
                                + [
                                    s.ScopeIn(
                                        chunk_id=shared_excerpt.id,
                                        quote=shared_excerpt.text,
                                        version_id=version.id,
                                        program_id=program.id,
                                        cycle_id=cycle.id,
                                        subject_id=subject.id,
                                        layer="cycle",
                                        basis="explicit",
                                    ),
                                    s.ScopeIn(
                                        chunk_id=second_excerpt.id,
                                        quote=second_excerpt.text,
                                        version_id=version.id,
                                        program_id=program.id,
                                        level_id=other_level.id,
                                        subject_id=subject.id,
                                        layer="level",
                                        basis="explicit",
                                    ),
                                ]
                            ),
                        )
                    assignment = s.CurriculumAssignmentIn(
                        edition_id=edition.id,
                        program_id=program.id,
                        subject_id=subject.id,
                        starts_on=now_utc().date(),
                    )
                    async with factory() as session:
                        with pytest.raises(HTTPException, match="Published curriculum"):
                            await curriculum.assign_edition(
                                session, admin, institution, assignment
                            )
                    async with factory() as session:
                        await curriculum.publish_edition(
                            session, admin, institution, edition.id
                        )
                    async with factory() as session:
                        await curriculum.assign_edition(
                            session, admin, institution, assignment
                        )
                    async with factory() as session:
                        references = await curriculum.references(
                            session, teacher, institution, group.id
                        )
                        assert [item["version_id"] for item in references] == [
                            version.id
                        ]
                        context, editions = await curriculum.resolve_context(
                            session, teacher, institution, group.id
                        )
                        matching = set(
                            (
                                await session.scalars(
                                    curriculum.applicable_scopes(
                                        institution, context, editions
                                    )
                                )
                            ).all()
                        )
                        assert matching == {
                            proposal.items[0].chunk_id,
                            shared_excerpt.id,
                        }
                    generation_input = cs.GenerationIn(
                        request_id=uuid.uuid4(),
                        version_ids=[version.id],
                        topic="Safe network design",
                        kind="single",
                        count=1,
                    )
                    async with factory() as session:
                        generated = await generation.create(
                            session, teacher, institution, group.id, generation_input
                        )
                    async with factory() as session:
                        duplicate_job = await generation.create(
                            session, teacher, institution, group.id, generation_input
                        )
                        assert duplicate_job.id == generated.id
                    async with factory() as session:
                        with pytest.raises(HTTPException):
                            await generation.create(
                                session, outsider, other, group.id, generation_input
                            )
                    generation_claim = await generation_worker.claim(factory)
                    assert (
                        generation_claim
                        and await generation_worker.claim(factory) is None
                    )
                    generation_provider = FakeProvider()
                    await generation_worker.run_job(
                        factory, (generated.id, uuid.uuid4()), generation_provider
                    )
                    assert generation_provider.calls == 0
                    await generation_worker.run_job(
                        factory, generation_claim, generation_provider
                    )
                    async with factory() as session:
                        ready_generation = await generation.read(
                            session, teacher, institution, group.id, generated.id
                        )
                        assert ready_generation.status == "ready", (
                            ready_generation.error_code
                        )
                        content = ready_generation.results[0]["content"]
                        assert content["state"] == "draft" and ready_generation.results[
                            0
                        ]["sources"][0]["page"] in (1, 2)
                    async with factory() as session:
                        with pytest.raises(HTTPException):
                            await generation.read(
                                session, teacher2, institution, group.id, generated.id
                            )
                    async with factory() as session:
                        saved_question = await classroom_service.question(
                            session,
                            teacher,
                            institution,
                            group.id,
                            cs.QuestionIn.model_validate(
                                {
                                    **content,
                                    "generation_job_id": generated.id,
                                    "generation_index": 0,
                                }
                            ),
                        )
                    assert (
                        saved_question.content["state"] == "draft"
                        and saved_question.content["sources"]
                    )
                    # No source can be forged by supplying a different owner's job.
                    async with factory() as session:
                        with pytest.raises(HTTPException):
                            await classroom_service.question(
                                session,
                                teacher2,
                                institution,
                                group.id,
                                cs.QuestionIn.model_validate(
                                    {
                                        **content,
                                        "generation_job_id": generated.id,
                                        "generation_index": 0,
                                    }
                                ),
                            )
                    for actor in (teacher, teacher2):
                        async with factory() as session:
                            answer = await service.ask(
                                session,
                                actor,
                                institution,
                                s.QueryIn(
                                    prompt="What does this unit cover?",
                                    version_ids=[version.id],
                                ),
                                provider,
                            )
                            assert answer["supported"] and answer["citations"][0][
                                "page"
                            ] in (1, 2)
                            assert answer["citations"][0]["version_id"] == str(
                                version.id
                            )
                    # Exercise actual routes and Pydantic response contracts.
                    app = FastAPI()
                    app.include_router(router)
                    app.include_router(classroom_router)

                    async def test_session():
                        async with factory() as session:
                            yield session

                    app.dependency_overrides[get_session] = test_session
                    app.dependency_overrides[current_user] = lambda: CurrentUser(
                        teacher, "teacher@example.test", True
                    )
                    app.dependency_overrides[get_provider] = lambda: provider
                    prefix = f"/api/v1/institutions/{institution}/curriculum"
                    async with AsyncClient(
                        transport=ASGITransport(app=app), base_url="http://test"
                    ) as client:
                        generation_path = f"/api/v1/institutions/{institution}/classrooms/{group.id}/question-generations"
                        accepted = await client.post(
                            generation_path,
                            json=generation_input.model_dump(mode="json"),
                        )
                        assert accepted.status_code == 202, accepted.text
                        assert accepted.json()["id"] == str(generated.id)
                        status = await client.get(generation_path + f"/{generated.id}")
                        assert (
                            status.status_code == 200
                            and status.json()["status"] == "ready"
                        )
                        invalid_generation = await client.post(
                            generation_path,
                            json={
                                **generation_input.model_dump(mode="json"),
                                "count": 100,
                            },
                        )
                        assert invalid_generation.status_code == 422
                        response = await client.post(
                            prefix + "/chat",
                            json={
                                "prompt": "Explain this unit",
                                "version_ids": [str(version.id)],
                            },
                        )
                        assert response.status_code == 200, response.text
                        citation = response.json()["citations"][0]
                        assert citation["document_title"] == document.title
                        assert citation["version_number"] == 1
                        assert citation["page"] in (1, 2)
                        detail = await client.get(prefix + f"/versions/{version.id}")
                        assert (
                            detail.status_code == 200
                            and detail.json()["status"] == "published"
                        )
                        invalid = await client.post(
                            prefix + "/chat",
                            json={"prompt": "Explain this unit", "version_ids": []},
                        )
                        assert invalid.status_code == 422
                        denied_request = await client.post(
                            f"/api/v1/institutions/{other}/curriculum/chat",
                            json={
                                "prompt": "Explain this unit",
                                "version_ids": [str(version.id)],
                            },
                        )
                        assert denied_request.status_code == 403
                    async with factory() as session:
                        with pytest.raises(HTTPException) as denied:
                            await service.ask(
                                session,
                                outsider,
                                other,
                                s.QueryIn(
                                    prompt="Show another institution",
                                    version_ids=[version.id],
                                ),
                                provider,
                            )
                        assert denied.value.status_code == 404
                    generated_before = provider.calls
                    async with factory() as session:
                        no_evidence = await service.ask(
                            session,
                            teacher,
                            institution,
                            s.QueryIn(
                                prompt="absent subject", version_ids=[version.id]
                            ),
                            provider,
                        )
                    assert (
                        not no_evidence["supported"]
                        and no_evidence["answer"] == ""
                        and provider.calls == generated_before
                    )
                    async with factory() as session:
                        plan = await service.create_plan(
                            session,
                            teacher,
                            institution,
                            s.PlanIn(
                                prompt="Plan the unit",
                                version_ids=[version.id],
                                group_id=group.id,
                                duration_minutes=40,
                                objectives="Understand network safety",
                            ),
                            provider,
                        )
                    async with factory() as session:
                        approved = await service.edit_plan(
                            session,
                            teacher,
                            institution,
                            plan.id,
                            s.PlanEdit(
                                revision=1,
                                text="Teacher reviewed activities",
                                approve=True,
                            ),
                        )
                    assert approved.status == "approved" and approved.revision == 2
                    async with factory() as session:
                        first_application = await plans.apply_plan(
                            session,
                            teacher,
                            institution,
                            plan.id,
                            s.PlanApplicationIn(group_id=group.id, plan_revision=2),
                        )
                    async with factory() as session:
                        second_application = await plans.apply_plan(
                            session,
                            teacher,
                            institution,
                            plan.id,
                            s.PlanApplicationIn(group_id=peer.id, plan_revision=2),
                        )
                    async with factory() as session:
                        await plans.report_progress(
                            session,
                            teacher,
                            institution,
                            first_application.id,
                            s.PlanProgressIn(revision=0, progress=50, notes="Reviewed"),
                        )
                    async with factory() as session:
                        assert (
                            await session.get(m.PlanApplication, first_application.id)
                        ).progress == 50
                        assert (
                            await session.get(m.PlanApplication, second_application.id)
                        ).progress == 0
                    # Personal sources cannot be shared by guessing their IDs.
                    async with factory() as session:
                        personal = await service.create_document(
                            session,
                            teacher,
                            institution,
                            s.DocumentIn(
                                title="Personal source",
                                scope="personal",
                                provenance="Synthetic",
                                license="Private",
                            ),
                        )
                    async with factory.begin() as session:
                        private = m.Version(
                            institution_id=institution,
                            document_id=personal.id,
                            number=1,
                            checksum="x" * 64,
                            object_key="personal-test",
                            size=10,
                            status="published",
                        )
                        session.add(private)
                        await session.flush()
                    async with factory() as session:
                        with pytest.raises(HTTPException):
                            await service.verify_versions(
                                session, teacher2, institution, [private.id]
                            )
                    assert await worker.claim(factory) is None
                    # Verified official sources are inaccessible across institutions
                    # until an authorized administrator explicitly adopts a version.
                    async with factory() as session:
                        official_document = await service.create_document(
                            session,
                            admin,
                            institution,
                            s.DocumentIn(
                                title="Synthetic official test source",
                                scope="official",
                                provenance="Fictional verified test publisher",
                                license="Synthetic test reuse permitted",
                            ),
                        )
                    async with factory.begin() as session:
                        official_version = m.Version(
                            institution_id=institution,
                            document_id=official_document.id,
                            number=1,
                            checksum="z" * 64,
                            object_key="official-test",
                            size=10,
                            status="published",
                            reviewed_by=admin,
                        )
                        session.add(official_version)
                        await session.flush()
                        session.add(
                            m.Chunk(
                                id=uuid.uuid4(),
                                version_id=official_version.id,
                                ordinal=0,
                                page=1,
                                section="Synthetic",
                                text=FACT,
                                model=settings.ai_embedding_model,
                                embedding=[1.0] + [0.0] * (m.DIMENSIONS - 1),
                            )
                        )
                    async with factory() as session:
                        with pytest.raises(HTTPException):
                            await service.verify_versions(
                                session, outsider, other, [official_version.id]
                            )
                    async with factory() as session:
                        await service.adopt(
                            session, outsider, other, official_version.id
                        )
                    async with factory() as session:
                        adopted_answer = await service.ask(
                            session,
                            outsider,
                            other,
                            s.QueryIn(
                                prompt="What is covered?",
                                version_ids=[official_version.id],
                            ),
                            provider,
                        )
                    assert adopted_answer["supported"] and adopted_answer["citations"][
                        0
                    ]["version_id"] == str(official_version.id)
                    # The worker retries at most three times without exposing
                    # partially indexed sources or publishing generated content.
                    async with factory.begin() as session:
                        failed_version = m.Version(
                            institution_id=institution,
                            document_id=document.id,
                            number=2,
                            checksum="f" * 64,
                            object_key="retry-test",
                            size=10,
                        )
                        session.add(failed_version)
                        await session.flush()
                        session.add(m.Job(version_id=failed_version.id))
                    failing = FakeProvider()
                    failing.embed = AsyncMock(
                        side_effect=HTTPException(502, "Provider failure")
                    )
                    for attempt_number in range(1, 4):
                        task = await worker.claim(factory)
                        assert task
                        await worker.run_job(factory, task, failing)
                        async with factory.begin() as session:
                            failed_job = await session.scalar(
                                select(m.Job).where(
                                    m.Job.version_id == failed_version.id
                                )
                            )
                            assert failed_job.attempts == attempt_number
                            if attempt_number < 3:
                                assert failed_job.status == "queued"
                                failed_job.next_run = now_utc() - timedelta(seconds=1)
                            else:
                                assert failed_job.status == "failed"
                    async with factory() as session:
                        assert (
                            await session.get(m.Version, failed_version.id)
                        ).status == "failed"
                        assert not (
                            await session.scalars(
                                select(m.Chunk.id).where(
                                    m.Chunk.version_id == failed_version.id
                                )
                            )
                        ).all()
                    with monkeypatch.context() as patch:
                        patch.setattr(settings, "rag_daily_calls", 1)
                        async with factory() as session:
                            with pytest.raises(HTTPException) as quota:
                                await service.ask(
                                    session,
                                    teacher,
                                    institution,
                                    s.QueryIn(
                                        prompt="Quota check", version_ids=[version.id]
                                    ),
                                    provider,
                                )
                            assert quota.value.status_code == 429
                    await scoped.run_sync(lambda sync: migrate(sync, downgrade=True))
                    assert (
                        await connection.scalar(
                            text(
                                "SELECT count(*) FROM pg_tables WHERE schemaname=:schema "
                                "AND tablename='document_chunks'"
                            ),
                            {"schema": schema},
                        )
                        == 0
                    )
                finally:
                    await transaction.rollback()
        finally:
            await engine.dispose()

    asyncio.run(scenario())
