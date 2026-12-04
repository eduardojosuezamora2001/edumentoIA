"""Refresh names and eligible teaching options in the authorized synthetic pilot."""

import argparse
import asyncio
import re
import uuid
from datetime import date
from urllib.parse import urlparse

from sqlalchemy import select, text
from sqlalchemy.engine import make_url

from app.academic import models as a
from app.academic import service as academic
from app.academic.catalog_repository import teaching_options
from app.core.config import get_settings
from app.core.database import create_session_factory
from app.identity_access.models import Profile
from app.students.models import StudentInstitutionRecord
from app.tenancy.models import (
    EducationalCircuit,
    Institution,
    InstitutionCircuitAssignment,
    RegionalEducationDirectorate,
)
from app.tenancy.repository import audit
from scripts.seed_academic_demo import upsert_demo
from scripts.seed_mep_territorial_demo import (
    ORG,
    PILOT_CENTERS,
    PROJECT,
    SOURCE,
    profile_id,
)
from scripts.territorial_demo_names import CENTERS, PROFILES, center_name, student_name

DEMO_STUDENT = re.compile(r"Estudiante (?:DEMO \d-\d-\d{2}|ficticio \d{2}-\d{2})")


async def attach_subject(session, subject):
    item_id = uuid.uuid5(ORG, "demo-classroom-catalog/" + subject.code)
    if subject.organization_item_id not in (None, item_id):
        return
    await upsert_demo(
        session,
        a.OrganizationAcademicItem,
        item_id,
        organization_id=ORG,
        code="PILOTO-" + subject.code,
        name=subject.name + " (prueba)",
        kind="course",
    )
    subject.organization_item_id = item_id


async def setup_pilot_course(session, institution):
    def key(name):
        return uuid.uuid5(institution, "demo-classroom-workshop/" + name)

    scope = {"institution_id": institution, "status": "active"}
    campus = await upsert_demo(
        session,
        a.Campus,
        key("campus"),
        **scope,
        code="DEMO-TALLER",
        name="Sede de prueba",
    )
    program = await upsert_demo(
        session,
        a.Program,
        key("program"),
        **scope,
        code="DEMO-TALLER",
        name="Talleres de prueba",
        kind="independent",
        modality="Presencial",
        organization_mode="course_based",
        allow_direct_enrollment=True,
        duration_unit="period",
        duration_value=1,
    )
    period = await upsert_demo(
        session,
        a.Period,
        key("period"),
        **scope,
        program_id=program.id,
        name="Período de pruebas 2026–2027",
        starts_on=date(2026, 11, 1),
        ends_on=date(2027, 4, 30),
    )
    subject = await upsert_demo(
        session,
        a.Subject,
        key("subject"),
        **scope,
        code="DEMO-TALLER",
        name="Taller de Matemáticas",
    )
    await attach_subject(session, subject)
    option = await upsert_demo(
        session,
        a.ProgramSubject,
        key("option"),
        institution_id=institution,
        program_id=program.id,
        subject_id=subject.id,
        level_id=None,
    )
    return campus.id, period.id, option.id


async def refresh(apply: bool):
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL required")
    url = make_url(settings.database_url)
    if (
        settings.app_env not in ("test", "local")
        or urlparse(settings.supabase_url or "").hostname != f"{PROJECT}.supabase.co"
        or (PROJECT not in (url.host or "") and PROJECT not in (url.username or ""))
    ):
        raise RuntimeError("The eduMentor pilot connection is required")
    async with create_session_factory()() as session, session.begin() as transaction:
        await session.execute(text("SELECT pg_advisory_xact_lock(20261126, 5)"))
        central = await profile_id(session, "authority-a")
        admin = await profile_id(session, "administrator")
        for alias, name in PROFILES.items():
            profile = await session.get(Profile, await profile_id(session, alias))
            if profile is None:
                raise RuntimeError("Missing synthetic user")
            if profile.display_name is None:
                profile.display_name = name
        targets = (
            await session.execute(
                select(
                    Institution, RegionalEducationDirectorate, EducationalCircuit.code
                )
                .join(
                    InstitutionCircuitAssignment,
                    InstitutionCircuitAssignment.institution_id == Institution.id,
                )
                .join(
                    EducationalCircuit,
                    EducationalCircuit.id == InstitutionCircuitAssignment.circuit_id,
                )
                .join(
                    RegionalEducationDirectorate,
                    RegionalEducationDirectorate.id
                    == EducationalCircuit.regional_directorate_id,
                )
                .where(
                    Institution.governing_organization_id == ORG,
                    Institution.name.like("DEMO 2026 %"),
                    InstitutionCircuitAssignment.ends_at.is_(None),
                    RegionalEducationDirectorate.source_ref == SOURCE,
                    EducationalCircuit.source_ref == SOURCE,
                )
                .order_by(RegionalEducationDirectorate.code, EducationalCircuit.code)
            )
        ).all()
        if len(targets) != 10 or len({row[1].id for row in targets}) != 5:
            raise RuntimeError("Expected the 10 known demo centers")
        renamed = 0
        for center_index, (center, region, circuit_code) in enumerate(targets):
            suffix = region.code.removeprefix("DEMO-")
            if circuit_code not in ("DEMO-01", "DEMO-02"):
                raise RuntimeError("Unexpected demo circuit")
            center.name = center_name(suffix, circuit_code == "DEMO-02")
            region.name = "DEMO DRE " + CENTERS[suffix][0]
            students = (
                await session.scalars(
                    select(StudentInstitutionRecord)
                    .where(
                        StudentInstitutionRecord.institution_id == center.id,
                        StudentInstitutionRecord.display_name.like("Estudiante%"),
                        StudentInstitutionRecord.status == "active",
                    )
                    .order_by(
                        StudentInstitutionRecord.display_name,
                        StudentInstitutionRecord.id,
                    )
                )
            ).all()
            for index, student in enumerate(students):
                if DEMO_STUDENT.fullmatch(student.display_name):
                    student.display_name = student_name(center_index * 100 + index)
                    renamed += 1
            if center.id in PILOT_CENTERS:
                await setup_pilot_course(session, center.id)
            else:
                subjects = (
                    await session.scalars(
                        select(a.Subject).where(
                            a.Subject.institution_id == center.id,
                            a.Subject.code.like("DEMO-AULA-%"),
                        )
                    )
                ).all()
                for subject in subjects:
                    await attach_subject(session, subject)
            audit(
                session,
                central,
                "demo.display_data_refreshed",
                organization_id=ORG,
                institution_id=center.id,
                reason=SOURCE,
            )
        await session.flush()
        assert (await academic.capabilities(session, admin, PILOT_CENTERS[0]))["manage"]
        assert (await session.execute(teaching_options(PILOT_CENTERS[0]))).first()
        print(
            f"{len(targets)} centers, 5 regional labels, {renamed} renamed students, {len(PROFILES)} synthetic profiles."
        )
        if not apply:
            await transaction.rollback()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    asyncio.run(refresh(args.apply))


if __name__ == "__main__":
    main()
