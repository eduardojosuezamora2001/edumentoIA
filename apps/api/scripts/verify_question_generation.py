"""Opt-in live-provider check. Synthetic database rows are always rolled back.

Uses configured provider credit; creates no Auth accounts and no Storage files.
Run from apps/api: uv run python scripts/verify_question_generation.py --run-live
"""

import argparse
import asyncio
import sys
import uuid
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.academic import models as a
from app.classroom import generation, generation_worker
from app.classroom import models as cm
from app.classroom import schemas as cs
from app.classroom import service as classroom
from app.core.config import get_settings
from app.documents_rag import models as dm
from app.documents_rag.providers import CompatibleProvider
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Profile,
    Role,
    now_utc,
)
from app.tenancy.models import GoverningOrganization, Institution

SOURCE = "A firewall filters network traffic. Authentication verifies identity. Encryption protects data in transit. These are three measures for safe network design."


async def verify():
    settings = get_settings()
    if settings.app_env not in ("local", "test") or not settings.database_url:
        raise RuntimeError("Only an authorized local/test configuration is allowed")
    provider = CompatibleProvider()
    vector = (await provider.embed([SOURCE]))[0]
    engine = create_async_engine(settings.database_url)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            factory = async_sessionmaker(
                connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )
            try:
                actor, institution = uuid.uuid4(), uuid.uuid4()
                async with factory.begin() as session:
                    session.add(Profile(id=actor, email=f"{actor}@example.test"))
                    await session.flush()
                    organization = GoverningOrganization(
                        name="Synthetic generation verification",
                        organization_type="OTHER",
                        evidence_ref="Synthetic, not an official authority",
                        status="active",
                    )
                    session.add(organization)
                    await session.flush()
                    session.add(
                        Institution(
                            id=institution,
                            governing_organization_id=organization.id,
                            name="Synthetic generation verification",
                            institution_type="test",
                            created_by=actor,
                            creation_key=uuid.uuid4(),
                            status="active",
                        )
                    )
                    await session.flush()
                    membership = InstitutionMembership(
                        institution_id=institution, user_id=actor
                    )
                    session.add(membership)
                    await session.flush()
                    role = await session.scalar(
                        select(Role.id).where(
                            Role.scope_type == "institution", Role.name == "teacher"
                        )
                    )
                    if role is None:
                        raise RuntimeError("Teacher role missing")
                    session.add(
                        InstitutionMembershipRole(
                            membership_id=membership.id, role_id=role
                        )
                    )
                    campus = a.Campus(
                        institution_id=institution, code="LIVE", name="Synthetic"
                    )
                    program = a.Program(
                        institution_id=institution,
                        code="LIVE",
                        name="Synthetic",
                        kind="independent",
                        modality="test",
                        duration_unit="hour",
                        duration_value=1,
                    )
                    subject = a.Subject(
                        institution_id=institution,
                        code="NET",
                        name="Synthetic networks",
                    )
                    session.add_all([campus, program, subject])
                    await session.flush()
                    level = a.Level(
                        institution_id=institution,
                        program_id=program.id,
                        position=1,
                        name="Synthetic",
                    )
                    period = a.Period(
                        institution_id=institution,
                        program_id=program.id,
                        name="Synthetic",
                        starts_on=now_utc().date(),
                        ends_on=(now_utc() + timedelta(days=2)).date(),
                    )
                    session.add_all([level, period])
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
                        code="LIVE",
                        capacity=10,
                        status="active",
                    )
                    session.add(group)
                    await session.flush()
                    session.add(
                        a.TeachingAssignment(
                            institution_id=institution,
                            group_id=group.id,
                            membership_id=membership.id,
                            assigned_by=actor,
                        )
                    )
                    document = dm.Document(
                        institution_id=institution,
                        owner_id=actor,
                        title="Synthetic network evidence",
                        scope="personal",
                        provenance="Synthetic test",
                        license="Synthetic reuse permitted",
                        subject_id=subject.id,
                    )
                    session.add(document)
                    await session.flush()
                    version = dm.Version(
                        institution_id=institution,
                        document_id=document.id,
                        number=1,
                        checksum="0" * 64,
                        object_key="synthetic-not-uploaded",
                        size=len(SOURCE),
                        status="published",
                        pages=1,
                    )
                    session.add(version)
                    await session.flush()
                    session.add(
                        dm.Chunk(
                            version_id=version.id,
                            ordinal=0,
                            page=1,
                            section="Network security",
                            text=SOURCE,
                            model=settings.ai_embedding_model,
                            embedding=vector,
                        )
                    )
                for kind in ("single", "multiple", "matching", "short", "essay"):
                    data = cs.GenerationIn(
                        request_id=uuid.uuid4(),
                        version_ids=[version.id],
                        topic=SOURCE,
                        kind=kind,
                        count=1,
                    )
                    async with factory() as session:
                        job = await generation.create(
                            session, actor, institution, group.id, data
                        )
                    token = uuid.uuid4()
                    async with factory.begin() as session:
                        own = await session.get(cm.GenerationJob, job.id)
                        own.status, own.attempts, own.lease_token, own.lease_until = (
                            "running",
                            1,
                            token,
                            now_utc() + timedelta(minutes=5),
                        )
                    # Never claim another user's queued job.
                    await generation_worker.run_job(factory, (job.id, token), provider)
                    async with factory() as session:
                        ready = await generation.read(
                            session, actor, institution, group.id, job.id
                        )
                        if ready.status != "ready":
                            print(
                                f"Live {kind}: failed; code={ready.error_code}",
                                flush=True,
                            )
                            raise RuntimeError("Generation failed")
                        result = ready.results[0]
                        assert result["content"]["state"] == "draft"
                        assert all(
                            item["quote"] in SOURCE and item["page"] == 1
                            for item in result["sources"]
                        )
                    async with factory() as session:
                        saved = await classroom.question(
                            session,
                            actor,
                            institution,
                            group.id,
                            cs.QuestionIn.model_validate(
                                {
                                    **result["content"],
                                    "generation_job_id": job.id,
                                    "generation_index": 0,
                                }
                            ),
                        )
                        assert (
                            saved.content["state"] == "draft"
                            and saved.content["sources"]
                        )
                    print(
                        f"Live {kind}: valid cited draft and teacher save OK",
                        flush=True,
                    )
            finally:
                await transaction.rollback()
                print(
                    "All synthetic rows rolled back; no user jobs processed.",
                    flush=True,
                )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-live", action="store_true", required=True)
    parser.parse_args()
    try:
        asyncio.run(verify())
    except Exception as error:  # noqa: BLE001 - CLI boundary must never print credentials
        print("Verification failed; type=" + type(error).__name__, flush=True)
        raise SystemExit(1) from None
