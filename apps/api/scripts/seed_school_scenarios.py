"""Populate an empty development database with Costa Rican school scenarios."""

import argparse
import asyncio
import getpass
import uuid
from datetime import date, timedelta
from urllib.parse import urlparse

import httpx
from sqlalchemy import select, text

from app.academic import models as academic
from app.academic.catalog_policy import cycles_for
from app.classroom import models as classroom
from app.classroom.schemas import ActivityIn, QuestionIn
from app.classroom.service import publish_draft
from app.core.config import get_settings
from app.core.database import create_session_factory
from app.identity_access import models as identity
from app.students import models as students
from app.students import sections
from app.students.schemas import SectionPlacementIn
from app.tenancy import models as tenancy
from app.tenancy.territorial_models import TerritorialGrant

DOMAIN = "edumentor.example.test"
EVIDENCE = "Escenario de formación institucional"
CENTERS = (
    ("cartago", "Colegio San Luis Gonzaga", "Cartago", False),
    ("san-carlos", "Liceo de San Carlos", "San Carlos", False),
    ("la-fortuna", "Colegio Técnico Profesional La Fortuna", "San Carlos", True),
    (
        "pocosol",
        "Colegio Técnico Profesional de Santa Rosa de Pocosol",
        "San Carlos",
        True,
    ),
)
PEOPLE = (
    (
        "Gabriela Brenes Morales",
        "Javier Chaves León",
        "Mariana Solano Rojas",
        "Lucía Calderón Mora",
        "Verónica Mora Vega",
    ),
    (
        "Esteban Quesada Araya",
        "Natalia Vargas Rojas",
        "Daniela Alfaro Soto",
        "Mateo Jiménez Castro",
        "Paola Castro León",
    ),
    (
        "Carolina Arias Salas",
        "Andrés Rojas Montero",
        "Mauricio Vega Brenes",
        "Valeria Ureña Núñez",
        "Silvia Núñez Vargas",
    ),
    (
        "Ricardo Campos Soto",
        "Melissa León Vargas",
        "Laura Chaves Arias",
        "Gabriel Porras Solís",
        "Rebeca Solís Araya",
    ),
)
STUDENT_NAMES = ("Sofía", "Samuel", "Isabel", "Sebastián", "Camila", "Diego")
ROLES = ("director", "administrator", "teacher", "student", "guardian")
CYCLES = (
    ("I Ciclo", 1, 3),
    ("II Ciclo", 4, 6),
    ("III Ciclo", 7, 9),
    ("Educación Diversificada", 10, 12),
)


def accounts():
    return {"autoridad-mep": "Adriana Vargas Mora"} | {
        f"{role}-{center[0]}": name
        for center, people in zip(CENTERS, PEOPLE, strict=True)
        for role, name in zip(ROLES, people, strict=True)
    }


async def add(session, model, **fields):
    row = model(**fields)
    session.add(row)
    await session.flush()
    return row


async def seed_activities(session, scope, group, subject, level, teacher, grade):
    now = identity.now_utc()
    prompts = (
        QuestionIn(
            kind="single",
            prompt="¿Qué información presenta la idea principal de un texto?",
            options=[
                {"id": "a", "text": "El tema central y lo más importante sobre él"},
                {"id": "b", "text": "Un detalle aislado del último párrafo"},
            ],
            expected=["a"],
            points=2,
            subject_id=subject.id,
            state="approved",
            feedback="La idea principal sintetiza lo esencial del texto.",
        ),
        QuestionIn(
            kind="short",
            prompt="¿Cómo se llama un texto breve que recoge las ideas principales?",
            expected=["resumen", "un resumen"],
            points=2,
            subject_id=subject.id,
            state="approved",
            feedback="Un resumen conserva lo esencial del texto original.",
        ),
    )
    questions = []
    for item in prompts:
        question = await add(
            session,
            classroom.Question,
            **scope,
            subject_id=subject.id,
            author_id=teacher,
            content=item.model_dump(mode="json") | {"origin_level_id": str(level.id)},
        )
        questions.append({"question_id": question.id, "points": item.points})
    for kind, title, items, points in (
        ("assignment", "Reseña de una lectura", [], 10),
        ("quiz", "Comprensión lectora", questions[:1], 2),
        ("exam", "Lectura y síntesis de textos", questions, 4),
    ):
        content = ActivityIn(
            title=f"{title} · {grade}.º",
            kind=kind,
            instructions=(
                "Escribí una reseña breve de una lectura de tu elección."
                if kind == "assignment"
                else "Leé cada enunciado antes de responder."
            ),
            opens_at=now - timedelta(days=1),
            closes_at=now + timedelta(days=30),
            points=points,
            questions=items,
            duration_minutes=20 if kind == "quiz" else 60,
        ).model_dump(mode="json")
        activity = await add(
            session,
            classroom.Activity,
            **scope,
            group_id=group.id,
            author_id=teacher,
            content=content,
        )
        await add(
            session,
            classroom.ActivityRevision,
            activity_id=activity.id,
            revision=1,
            content=content,
            actor_id=teacher,
        )
        await publish_draft(session, teacher, scope["institution_id"], activity)


async def seed_center(
    session, center, users, roles, organization, actor, region, catalog
):
    slug, name, jurisdiction, technical = center
    institution = await add(
        session,
        tenancy.Institution,
        governing_organization_id=organization,
        name=name,
        institution_type="technical_college" if technical else "college",
        creation_key=uuid.uuid4(),
        jurisdiction=jurisdiction,
        created_by=actor,
        status="active",
    )
    scope = {"institution_id": institution.id}
    await add(
        session,
        tenancy.InstitutionCircuitAssignment,
        **scope,
        organization_id=organization,
        circuit_id=region.id,
        starts_at=identity.now_utc(),
        evidence_ref=EVIDENCE,
    )
    members = {}
    for role in ROLES:
        member = await add(
            session,
            identity.InstitutionMembership,
            **scope,
            user_id=users[f"{role}-{slug}"],
        )
        await add(
            session,
            identity.InstitutionMembershipRole,
            membership_id=member.id,
            role_id=roles["institution", role],
            granted_by=actor,
        )
        members[role] = member
    director = members["director"].user_id
    await add(
        session,
        identity.DirectorAssignment,
        **scope,
        membership_id=members["director"].id,
        appointed_by=actor,
    )
    program = await add(
        session,
        academic.Program,
        **scope,
        code="SEC-TEC" if technical else "SEC-ACA",
        name="Secundaria técnica" if technical else "Secundaria académica",
        kind="formal",
        modality="Presencial",
        organization_mode="section_based",
        duration_value=1,
        duration_unit="period",
        status="active",
    )
    year = date.today().year
    period = await add(
        session,
        academic.Period,
        **scope,
        program_id=program.id,
        name=f"Curso lectivo {year}",
        starts_on=date(year, 2, 1),
        ends_on=date(year, 12, 31),
        status="active",
    )
    campus = await add(
        session, academic.Campus, **scope, name="Sede central", code="CENTRAL"
    )
    for position, (cycle_name, first, last) in enumerate(CYCLES, start=1):
        if last < 7:
            continue
        cycle = await add(
            session,
            academic.Cycle,
            **scope,
            program_id=program.id,
            name=cycle_name,
            position=position,
        )
        for grade in range(first, min(last, 12 if technical else 11) + 1):
            level = await add(
                session,
                academic.Level,
                **scope,
                program_id=program.id,
                cycle_id=cycle.id,
                position=grade,
                name=f"{grade}.º año",
            )
            section = await add(
                session,
                academic.Section,
                **scope,
                program_id=program.id,
                period_id=period.id,
                level_id=level.id,
                code=f"{grade}-1",
                name=f"Sección {grade}-1",
            )
            subject = await add(
                session,
                academic.Subject,
                **scope,
                code=f"ESP-{grade:02}",
                name="Español",
                organization_item_id=catalog[grade],
                status="active",
            )
            plan = await add(
                session,
                academic.ProgramSubject,
                **scope,
                program_id=program.id,
                subject_id=subject.id,
                level_id=level.id,
            )
            offering = await add(
                session,
                academic.Offering,
                **scope,
                program_id=program.id,
                program_subject_id=plan.id,
                period_id=period.id,
                status="active",
            )
            group = await add(
                session,
                academic.Group,
                **scope,
                offering_id=offering.id,
                campus_id=campus.id,
                code=f"ESP-{grade}-1",
                capacity=30,
                status="active",
            )
            await add(
                session,
                academic.SectionGroup,
                **scope,
                section_id=section.id,
                group_id=group.id,
            )
            teacher = members["teacher"]
            await add(
                session,
                academic.TeachingAssignment,
                **scope,
                group_id=group.id,
                membership_id=teacher.id,
                assigned_by=director,
                status="active",
            )
            student = await add(session, students.Student)
            name = (
                accounts()[f"student-{slug}"]
                if grade == 7
                else f"{STUDENT_NAMES[grade - 7]} {PEOPLE[CENTERS.index(center)][3].split(' ', 1)[1]}"
            )
            record = await add(
                session,
                students.StudentInstitutionRecord,
                **scope,
                student_id=student.id,
                display_name=name,
                linked_user_id=members["student"].user_id if grade == 7 else None,
            )
            placement_input = SectionPlacementIn(
                section_id=section.id, reason="Matrícula inicial"
            )
            placement = await sections.prepare(
                session, institution.id, record.id, placement_input
            )
            changes = await sections.preview(session, placement)
            if changes.conflicts:
                raise RuntimeError(f"Placement blocked in {slug}, grade {grade}")
            await sections.apply_placement(
                session,
                director,
                placement,
                placement_input,
                changes,
                {"optional": [], "excluded": []},
            )
            if grade == 7:
                await add(
                    session,
                    students.GuardianLink,
                    **scope,
                    record_id=record.id,
                    guardian_user_id=members["guardian"].user_id,
                    relationship_type="Madre",
                    evidence_ref=EVIDENCE,
                    can_view_attendance=True,
                    can_view_grades=True,
                    verified_by=director,
                )
            await seed_activities(
                session, scope, group, subject, level, teacher.user_id, grade
            )


async def populate(session, users):
    roles = {
        (r.scope_type, r.name): r.id
        for r in await session.scalars(select(identity.Role))
    }
    for alias, name in accounts().items():
        await add(
            session,
            identity.Profile,
            id=users[alias],
            email=f"{alias}@{DOMAIN}",
            display_name=name,
        )
    actor = users["autoridad-mep"]
    now = identity.now_utc()
    org = await add(
        session,
        tenancy.GoverningOrganization,
        name="Ministerio de Educación Pública",
        organization_type="MEP",
        evidence_ref=EVIDENCE,
        status="active",
        verified_by=actor,
        verified_at=now,
    )
    member = await add(
        session,
        identity.OrganizationMembership,
        organization_id=org.id,
        user_id=actor,
        verified_at=now,
        verified_by=actor,
        evidence_ref=EVIDENCE,
    )
    for role in ("authority", "mep_central"):
        await add(
            session,
            identity.OrganizationMembershipRole,
            membership_id=member.id,
            role_id=roles["organization", role],
        )
    await add(
        session,
        TerritorialGrant,
        membership_id=member.id,
        organization_id=org.id,
        profile="mep_central",
        granted_by=actor,
        evidence_ref=EVIDENCE,
    )
    circuits = {}
    for center in CENTERS:
        jurisdiction = center[2]
        if jurisdiction not in circuits:
            region = await add(
                session,
                tenancy.RegionalEducationDirectorate,
                organization_id=org.id,
                code=jurisdiction.upper().replace(" ", "-"),
                name=f"Dirección Regional de Educación de {jurisdiction}",
            )
            circuits[jurisdiction] = await add(
                session,
                tenancy.EducationalCircuit,
                organization_id=org.id,
                regional_directorate_id=region.id,
                code="FORMACION",
                name=f"Circuito de formación · {jurisdiction}",
            )
    catalog = {}
    for cycle_code, grades in cycles_for("MEP").items():
        for grade in grades:
            item = await add(
                session,
                academic.OrganizationAcademicItem,
                organization_id=org.id,
                code=f"ESP-{grade:02}",
                name=f"Español · {grade}.º",
                kind="subject",
                cycle_code=cycle_code,
                grade_position=grade,
            )
            catalog[grade] = item.id
    for center in CENTERS:
        await seed_center(
            session, center, users, roles, org.id, actor, circuits[center[2]], catalog
        )


async def run(password, expected_auth_host, replace=False):
    settings = get_settings()
    if (
        settings.app_env != "local"
        or not settings.supabase_url
        or not settings.database_url
    ):
        raise RuntimeError(
            "Use a dedicated development database and configure both URLs"
        )
    if urlparse(settings.supabase_url).hostname != expected_auth_host:
        raise RuntimeError("Supabase Auth host does not match the supplied host")
    if not settings.supabase_storage_secret_key:
        raise RuntimeError("A server-side Supabase key is required")
    secret = settings.supabase_storage_secret_key.get_secret_value()
    headers = {"apikey": secret, "Authorization": f"Bearer {secret}"}
    factory = create_session_factory()
    users = {}
    async with httpx.AsyncClient(headers=headers, timeout=20) as client:
        endpoint = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users"
        async with factory() as session:
            old_users = (await session.scalars(text("SELECT id FROM auth.users"))).all()
            if not replace and await session.scalar(
                select(tenancy.Institution.id).limit(1)
            ):
                raise RuntimeError("Use an empty application database")
            if not replace and old_users:
                raise RuntimeError("Use a development Auth database with no accounts")
        try:
            for alias in accounts():
                response = await client.post(
                    endpoint,
                    json={
                        "email": f"{alias}@{DOMAIN}",
                        "password": password,
                        "email_confirm": True,
                    },
                )
                if not response.is_success:
                    raise RuntimeError(
                        f"Auth rejected {alias} (HTTP {response.status_code})"
                    )
                users[alias] = uuid.UUID(response.json()["id"])
            async with factory() as session, session.begin():
                for user_id in users.values():
                    if not await session.scalar(
                        text("SELECT id FROM auth.users WHERE id = :id"),
                        {"id": user_id},
                    ):
                        raise RuntimeError(
                            "Postgres and Auth point to different projects"
                        )
                if replace:
                    tables = (
                        await session.scalars(
                            text("""
                        SELECT format('%I.%I', schemaname, tablename)
                        FROM pg_tables
                        WHERE schemaname = 'public'
                          AND tablename NOT IN ('alembic_version', 'roles', 'role_permissions')
                        ORDER BY tablename
                    """)
                        )
                    ).all()
                    await session.execute(text("SET LOCAL lock_timeout = '5s'"))
                    await session.execute(text("TRUNCATE TABLE " + ", ".join(tables)))
                await populate(session, users)
        except Exception:
            for user_id in users.values():
                try:
                    response = await client.delete(f"{endpoint}/{user_id}")
                    response.raise_for_status()
                except httpx.HTTPError:
                    print(f"Check synthetic Auth user {user_id}")
            raise
        if replace:
            failed = []
            for user_id in old_users:
                try:
                    response = await client.delete(f"{endpoint}/{user_id}")
                    response.raise_for_status()
                except httpx.HTTPError:
                    failed.append(str(user_id))
            if failed:
                raise RuntimeError(
                    f"Academic data replaced. Previous Auth accounts left: {len(failed)}"
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace application data and old Auth accounts",
    )
    parser.add_argument(
        "--auth-host", help="Expected host of the isolated development Auth service"
    )
    args = parser.parse_args()
    if args.auth_host:
        asyncio.run(
            run(getpass.getpass("Temporary password: "), args.auth_host, args.replace)
        )
    for alias, name in accounts().items():
        print(f"{alias}@{DOMAIN} | {name}")


if __name__ == "__main__":
    main()
