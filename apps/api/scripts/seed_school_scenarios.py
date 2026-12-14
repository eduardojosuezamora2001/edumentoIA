"""Populate an empty development database with Costa Rican school scenarios."""

import argparse
import asyncio
import getpass
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from urllib.parse import quote, urlparse

import httpx
from sqlalchemy import select, text

from app.academic import models as academic
from app.academic.catalog_policy import cycles_for
from app.attendance import models as attendance
from app.classroom import models as classroom
from app.classroom.schemas import ActivityIn, QuestionIn
from app.classroom.service import publish_draft
from app.core.config import get_settings
from app.core.database import create_session_factory
from app.gradebook import models as gradebook
from app.identity_access import models as identity
from app.students import models as students
from app.students import sections
from app.students.schemas import SectionPlacementIn
from app.tenancy import models as tenancy
from app.tenancy.territorial_models import TerritorialGrant

DOMAIN = "edumentor.example.test"
EVIDENCE = "Datos sintéticos de prueba; no corresponden a expedientes reales."
CENTERS = (
    ("pavas", "Liceo de Pavas", "San José Oeste", False, "3968", "San José", "San José", "Pavas"),
    ("acosta", "Colegio Técnico Profesional de Acosta", "Desamparados", True, "4162", "San José", "Acosta", "San Ignacio"),
    ("puriscal", "Colegio Técnico Profesional de Puriscal", "Puriscal", True, None, "San José", "Puriscal", "Santiago"),
)
PEOPLE = (
    (
        "Gabriela Brenes Morales", "Javier Chaves León", "Mariana Solano Rojas",
        "Andrés Chacón Vega", "Daniela Alfaro Soto", "Lucía Calderón Mora",
        "Verónica Mora Vega", "Sofía Herrera Brenes", "Patricia Brenes Mora",
    ),
    (
        "Esteban Quesada Araya", "Natalia Vargas Rojas", "Mauricio Vega Brenes",
        "Carolina Arias Salas", "Ricardo Campos Soto", "Mateo Jiménez Castro",
        "Paola Castro León", "Isabel Vega Vargas", "Claudia Brenes Rojas",
    ),
    (
        "Valeria Ureña Núñez", "Silvia Núñez Vargas", "Laura Chaves Arias",
        "Gabriel Porras Solís", "Melissa León Vargas", "Samuel Solís Araya",
        "Rebeca Solís Araya", "Sebastián Porras Ureña", "María Chaves Rojas",
    ),
)
STUDENT_NAMES = ("Sofía", "Samuel", "Isabel", "Sebastián", "Camila", "Diego")
ROLES = ("director", "administrator", "teacher-espanol", "teacher-matematicas", "teacher-ciencias", "teacher-sociales", "teacher-ingles", "student", "guardian")
CYCLES = (
    ("I Ciclo", 1, 3),
    ("II Ciclo", 4, 6),
    ("III Ciclo", 7, 9),
    ("Educación Diversificada", 10, 12),
)
SUBJECTS = (
    ("ESP", "Español", "teacher-espanol"),
    ("MAT", "Matemáticas", "teacher-matematicas"),
    ("CIE", "Ciencias", "teacher-ciencias"),
    ("SOC", "Estudios Sociales", "teacher-sociales"),
    ("ING", "Inglés", "teacher-ingles"),
)
SUBJECT_NAMES = {code: name for code, name, _teacher_role in SUBJECTS}
TEACHER_BY_SUBJECT = {
    code: role for code, _name, role in SUBJECTS
}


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


async def seed_activities(
    session,
    scope,
    group,
    subject,
    level,
    teacher,
    grade,
    subject_code,
    enrollment,
    year,
    *,
    historical=False,
):
    now = identity.now_utc()
    topic = {
        "ESP": (
            "idea principal de un texto",
            "resumen que reúne las ideas principales",
            "El tema central y lo más importante sobre él",
            "Un detalle aislado del último párrafo",
        ),
        "MAT": (
            "equivalencia de fracciones",
            "operación 3/4 + 1/4",
            "Dos fracciones equivalentes representan la misma cantidad",
            "Las fracciones equivalentes siempre tienen denominadores distintos",
        ),
        "CIE": (
            "relación entre productores y consumidores en un ecosistema",
            "función de las raíces en las plantas",
            "El flujo de energía conecta a los organismos de un ecosistema",
            "Los consumidores producen toda su energía sin alimentarse",
        ),
        "SOC": (
            "participación democrática en una comunidad",
            "responsabilidad de los gobiernos locales",
            "La participación ciudadana contribuye a las decisiones colectivas",
            "La ciudadanía no puede participar en asuntos comunales",
        ),
        "ING": (
            "the main idea of a short text",
            "the correct use of the verb to be",
            "The main idea tells what a text is mostly about",
            "The main idea is an unrelated detail",
        ),
    }[subject_code]
    prompts = (
        QuestionIn(
            kind="single",
            prompt=f"¿Cuál afirmación explica mejor {topic[0]}?" if subject_code != "ING" else "Which statement best explains the main idea of a short text?",
            options=[{"id": "a", "text": topic[2]}, {"id": "b", "text": topic[3]}],
            expected=["a"],
            points=2,
            subject_id=subject.id,
            state="approved",
            feedback="La respuesta correcta resume el concepto trabajado en clase.",
        ),
        QuestionIn(
            kind="single",
            prompt=f"¿Qué opción corresponde a {topic[1]}?" if subject_code != "ING" else "Choose the sentence that uses the verb to be correctly.",
            options=[{"id": "a", "text": "La opción que aplica correctamente el concepto estudiado"}, {"id": "b", "text": "La opción que contradice el concepto estudiado"}],
            expected=["a"],
            points=2,
            subject_id=subject.id,
            state="approved",
            feedback="Se comprobó la comprensión del contenido del curso.",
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
    scheme = await add(
        session,
        gradebook.GradeScheme,
        institution_id=scope["institution_id"],
        offering_id=group.offering_id,
        name=f"Evaluación del curso lectivo {year}",
        status="active",
        created_by=teacher,
    )
    category = await add(
        session,
        gradebook.GradeCategory,
        institution_id=scope["institution_id"],
        scheme_id=scheme.id,
        name="Evaluaciones y trabajos",
        weight=100,
    )
    activities = []
    for kind, title, items, points in (
        ("assignment", f"Trabajo de {SUBJECT_NAMES[subject_code]}", [], 10),
        ("project", f"Proyecto de aplicación · {SUBJECT_NAMES[subject_code]}", [], 15),
        ("quiz", f"Quiz de contenidos · {SUBJECT_NAMES[subject_code]}", questions[:1], 2),
        ("exam", f"Prueba de contenidos · {SUBJECT_NAMES[subject_code]}", questions, 4),
    ):
        opens_at = datetime(year, 2 if historical else 11, 1, tzinfo=now.tzinfo)
        closes_at = datetime(year, 12, 15 if historical else 31, tzinfo=now.tzinfo)
        content = ActivityIn(
            title=f"{title} · {grade}.º",
            kind=kind,
            instructions=(
                f"Completá la actividad de {SUBJECT_NAMES[subject_code]} con base en los contenidos del curso lectivo {year}."
            ),
            opens_at=opens_at,
            closes_at=closes_at,
            points=points,
            questions=items,
            duration_minutes=20 if kind == "quiz" else 60,
        ).model_dump(mode="json")
        snapshots = []
        for item in content["questions"]:
            question = await session.get(classroom.Question, item["question_id"])
            snapshots.append(
                {"id": str(question.id), "points": str(item["points"]), "content": question.content}
            )
        content["snapshots"] = snapshots
        activity = await add(
            session,
            classroom.Activity,
            **scope,
            group_id=group.id,
            author_id=teacher,
            content=content,
            status="closed" if historical else "draft",
        )
        await add(
            session,
            classroom.ActivityRevision,
            activity_id=activity.id,
            revision=1,
            content=content,
            actor_id=teacher,
        )
        if not historical:
            await publish_draft(session, teacher, scope["institution_id"], activity)
        activities.append((activity, content))

    for index, (activity, content) in enumerate(activities):
        maximum = content["points"]
        item = await add(
            session,
            gradebook.GradeItem,
            institution_id=scope["institution_id"],
            group_id=group.id,
            activity_id=activity.id,
            category_id=category.id,
            max_points=maximum,
            created_by=teacher,
        )
        is_assessment = activity.content["kind"] in ("quiz", "exam")
        attempt = None
        if is_assessment and enrollment is not None:
            record = await session.get(students.StudentInstitutionRecord, enrollment.record_id)
            if record and record.linked_user_id:
                attempt = await add(
                    session,
                    classroom.Attempt,
                    institution_id=scope["institution_id"],
                    activity_id=activity.id,
                    student_id=record.linked_user_id,
                    number=1,
                    status="released",
                    started_at=datetime.fromisoformat(content["opens_at"]) if historical else activity.created_at,
                    expires_at=datetime.fromisoformat(content["closes_at"]),
                    submitted_at=datetime.fromisoformat(content["closes_at"]),
                    revision=1,
                    answers={entry["id"]: entry["content"]["expected"][0] for entry in content["snapshots"]},
                    grades={entry["id"]: {"points": entry["points"], "feedback": "Respuesta correcta.", "manual": False} for entry in content["snapshots"]},
                )
        if enrollment is not None:
            points = (
                Decimal(str(maximum))
                if attempt is not None
                else max(Decimal(0), Decimal(str(maximum)) - Decimal(index % 3))
            )
            await add(
                session,
                gradebook.GradeEntry,
                institution_id=scope["institution_id"],
                group_id=group.id,
                item_id=item.id,
                enrollment_id=enrollment.id,
                points=min(points, Decimal(str(maximum))),
                status="published",
                source="assessment" if attempt else "manual",
                source_attempt_id=attempt.id if attempt else None,
                comment="Nota sintética para validar el expediente académico.",
                recorded_by=teacher,
                recorded_at=datetime.fromisoformat(content["closes_at"]) if historical else now,
            )


async def seed_center(
    session, center, users, roles, organization, actor, catalog
):
    slug, name, jurisdiction, technical, official_code, province, canton, district = center
    institution = await add(
        session,
        tenancy.Institution,
        governing_organization_id=organization,
        name=name,
        institution_type="technical_college" if technical else "college",
        official_code=official_code,
        creation_key=uuid.uuid4(),
        jurisdiction=jurisdiction,
        province=province,
        canton=canton,
        district=district,
        created_by=actor,
        status="active",
    )
    scope = {"institution_id": institution.id}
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
            role_id=roles["institution", "teacher" if role.startswith("teacher-") else role],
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
    year = 2026
    period = await add(
        session, academic.Period, **scope, program_id=program.id,
        name=f"Curso lectivo {year}", starts_on=date(year, 2, 1),
        ends_on=date(year, 12, 31), status="active",
    )
    campus = await add(
        session, academic.Campus, **scope, name="Sede central", code="CENTRAL"
    )
    grades = list(range(7, 13 if technical else 12))
    levels = {}
    subjects = {}
    plans = {}
    for position, (cycle_name, first, last) in enumerate(CYCLES, start=1):
        if last < 7:
            continue
        cycle = await add(session, academic.Cycle, **scope, program_id=program.id,
                          name=cycle_name, position=position)
        for grade in grades:
            if not first <= grade <= last:
                continue
            levels[grade] = await add(
                session, academic.Level, **scope, program_id=program.id,
                cycle_id=cycle.id, position=grade, name=f"{grade}.º año",
            )
    for grade in grades:
        for code, title, _teacher_role in SUBJECTS:
            subject = await add(
                session, academic.Subject, **scope, code=f"{code}-{grade:02}",
                name=title, organization_item_id=catalog[code, grade], status="active",
            )
            subjects[code, grade] = subject
            plans[code, grade] = await add(
                session, academic.ProgramSubject, **scope, program_id=program.id,
                subject_id=subject.id, level_id=levels[grade].id,
            )

    current_records = {}
    current_enrollments = {}
    for grade in grades:
        section = await add(
            session, academic.Section, **scope, program_id=program.id,
            period_id=period.id, level_id=levels[grade].id, code=f"{grade}-1",
            name=f"Sección {grade}-1",
        )
        groups = {}
        for code, title, teacher_role in SUBJECTS:
            plan = plans[code, grade]
            offering = await add(
                session, academic.Offering, **scope, program_id=program.id,
                program_subject_id=plan.id, period_id=period.id, status="active",
            )
            group = await add(
                session, academic.Group, **scope, offering_id=offering.id,
                campus_id=campus.id, code=f"{grade}-1", capacity=30,
                status="active",
            )
            groups[code] = group
            await add(session, academic.SectionGroup, **scope,
                      section_id=section.id, group_id=group.id)
            teacher = members[teacher_role]
            await add(
                session, academic.TeachingAssignment, **scope, group_id=group.id,
                membership_id=teacher.id, assigned_by=director, status="active",
            )

        student = await add(session, students.Student)
        linked = grade == 9
        surname = PEOPLE[CENTERS.index(center)][5].split(" ", 1)[1]
        display_name = (
            accounts()[f"student-{slug}"] if linked
            else f"{STUDENT_NAMES[(grade - 7) % len(STUDENT_NAMES)]} {surname}"
        )
        record = await add(
            session, students.StudentInstitutionRecord, **scope,
            student_id=student.id, display_name=display_name,
            linked_user_id=members["student"].user_id if linked else None,
        )
        current_records[grade] = record
        placement_input = SectionPlacementIn(section_id=section.id, reason="Matrícula del curso lectivo 2026")
        placement = await sections.prepare(session, institution.id, record.id, placement_input)
        changes = await sections.preview(session, placement)
        if changes.conflicts:
            raise RuntimeError(f"Placement blocked in {slug}, grade {grade}")
        await sections.apply_placement(
            session, director, placement, placement_input, changes,
            {"optional": [], "excluded": []},
        )
        for code, group in groups.items():
            enrollment = await session.scalar(
                select(students.Enrollment).where(
                    students.Enrollment.record_id == record.id,
                    students.Enrollment.group_id == group.id,
                    students.Enrollment.status == "active",
                )
            )
            current_enrollments[grade, code] = enrollment
            await seed_activities(
                session, scope, group, subjects[code, grade], levels[grade],
                members[TEACHER_BY_SUBJECT[code]].user_id,
                grade, code, enrollment, year,
            )
            attendance_day = date(year, 3, 10)
            class_session = await add(
                session, attendance.ClassSession, **scope, group_id=group.id,
                occurs_on=attendance_day, label="Lección de seguimiento",
                created_by=members[TEACHER_BY_SUBJECT[code]].user_id,
            )
            await add(
                session, attendance.AttendanceEntry, **scope, group_id=group.id,
                session_id=class_session.id, enrollment_id=enrollment.id,
                status="present" if (grade + len(code)) % 4 else "late",
                observation="Registro sintético para validar asistencia.",
                recorded_by=members[TEACHER_BY_SUBJECT[code]].user_id,
            )
        if linked:
            await add(
                session, students.GuardianLink, **scope, record_id=record.id,
                guardian_user_id=members["guardian"].user_id,
                relationship_type="Madre", evidence_ref=EVIDENCE,
                can_view_attendance=True, can_view_grades=True,
                verified_by=director,
            )

    # The linked ninth-grade student has a coherent promotion history: grades 7, 8 and 9.
    longitudinal_record = current_records[9]
    previous_membership = None
    for historical_year, historical_grade in ((2024, 7), (2025, 8)):
        historical_period = await add(
            session, academic.Period, **scope, program_id=program.id,
            name=f"Curso lectivo {historical_year}",
            starts_on=date(historical_year, 2, 1), ends_on=date(historical_year, 12, 31),
            status="closed",
        )
        section = await add(
            session, academic.Section, **scope, program_id=program.id,
            period_id=historical_period.id, level_id=levels[historical_grade].id,
            code=f"{historical_grade}-1", name=f"Sección {historical_grade}-1",
        )
        history_groups = {}
        for code, _title, teacher_role in SUBJECTS:
            offering = await add(
                session, academic.Offering, **scope, program_id=program.id,
                program_subject_id=plans[code, historical_grade].id,
                period_id=historical_period.id, status="closed",
            )
            group = await add(
                session, academic.Group, **scope, offering_id=offering.id,
                campus_id=campus.id, code=f"{historical_grade}-1",
                capacity=30, status="closed",
            )
            history_groups[code] = group
            await add(session, academic.SectionGroup, **scope,
                      section_id=section.id, group_id=group.id)
            teacher = members[teacher_role]
            await add(
                session, academic.TeachingAssignment, **scope, group_id=group.id,
                membership_id=teacher.id, assigned_by=director, status="ended",
            )
        start_at = datetime(historical_year, 2, 1, tzinfo=UTC)
        end_at = datetime(historical_year, 12, 31, 23, 59, tzinfo=UTC)
        membership = await add(
            session, students.SectionMembership, **scope,
            record_id=longitudinal_record.id, section_id=section.id,
            period_id=historical_period.id, previous_id=previous_membership.id if previous_membership else None,
            started_at=start_at, ended_at=end_at, assigned_by=director,
            reason="Registro histórico sintético de promoción anual",
            group_choices={"optional": [], "excluded": []},
        )
        previous_membership = membership
        for code, group in history_groups.items():
            enrollment = await add(
                session, students.Enrollment, **scope,
                record_id=longitudinal_record.id, group_id=group.id,
                status="transferred", started_at=start_at, ended_at=end_at,
                manual_origin="direct",
            )
            await add(
                session, students.SectionEnrollmentOrigin,
                membership_id=membership.id, enrollment_id=enrollment.id,
                institution_id=institution.id, record_id=longitudinal_record.id,
                started_at=start_at, ended_at=end_at,
            )
            await seed_activities(
                session, scope, group, subjects[code, historical_grade],
                levels[historical_grade],
                members[TEACHER_BY_SUBJECT[code]].user_id,
                historical_grade, code, enrollment, historical_year, historical=True,
            )
            await add(
                session, gradebook.GroupClosure, **scope,
                group_id=group.id, closed_by=director, closed_at=end_at,
            )
            class_session = await add(
                session, attendance.ClassSession, **scope, group_id=group.id,
                occurs_on=date(historical_year, 4, 12), label="Lección de seguimiento",
                created_by=members[TEACHER_BY_SUBJECT[code]].user_id,
            )
            await add(
                session, attendance.AttendanceEntry, **scope, group_id=group.id,
                session_id=class_session.id, enrollment_id=enrollment.id,
                status="present" if historical_year == 2024 else "absent",
                observation="Registro histórico sintético para validación.",
                recorded_by=members[TEACHER_BY_SUBJECT[code]].user_id,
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
    catalog = {}
    for code, subject_name, _teacher_role in SUBJECTS:
        for cycle_code, grades in cycles_for("MEP").items():
            for grade in grades:
                item = await add(
                    session,
                    academic.OrganizationAcademicItem,
                    organization_id=org.id,
                    code=f"{code}-{grade:02}",
                    name=f"{subject_name} · {grade}.º",
                    kind="subject",
                    cycle_code=cycle_code,
                    grade_position=grade,
                )
                catalog[code, grade] = item.id
    for center in CENTERS:
        await seed_center(
            session, center, users, roles, org.id, actor, catalog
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
    created_users = set()
    async with httpx.AsyncClient(headers=headers, timeout=20) as client:
        endpoint = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users"
        async with factory() as session:
            old_users = (await session.scalars(text("SELECT id FROM auth.users"))).all()
            existing_storage = (
                await session.execute(text("SELECT bucket_id, name FROM storage.objects"))
            ).all()
            if not replace and await session.scalar(
                select(tenancy.Institution.id).limit(1)
            ):
                raise RuntimeError("Use an empty application database")
            if not replace and old_users:
                raise RuntimeError("Use a development Auth database with no accounts")
        try:
            existing_by_email = {}
            if replace:
                response = await client.get(endpoint, params={"page": 1, "per_page": 1000})
                response.raise_for_status()
                payload = response.json()
                auth_rows = payload.get("users", []) if isinstance(payload, dict) else payload
                existing_by_email = {
                    row["email"].casefold(): row["id"]
                    for row in auth_rows
                    if row.get("email") and row.get("id")
                }
            for alias in accounts():
                email = f"{alias}@{DOMAIN}"
                body = {"email": email, "password": password, "email_confirm": True}
                existing_id = existing_by_email.get(email.casefold())
                if existing_id:
                    response = await client.put(f"{endpoint}/{existing_id}", json=body)
                else:
                    response = await client.post(endpoint, json=body)
                if not response.is_success:
                    raise RuntimeError(
                        f"Auth rejected {alias} (HTTP {response.status_code})"
                    )
                user_id = uuid.UUID(response.json()["id"])
                users[alias] = user_id
                if not existing_id:
                    created_users.add(user_id)
            if replace and existing_storage:
                for bucket, object_name in existing_storage:
                    object_url = (
                        f"{settings.supabase_url.rstrip('/')}/storage/v1/object/"
                        f"{quote(bucket, safe='')}/{quote(object_name, safe='/')}"
                    )
                    response = await client.delete(object_url)
                    if not response.is_success and response.status_code != 404:
                        raise RuntimeError(
                            f"Could not remove a stored development file (HTTP {response.status_code})"
                        )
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
            for user_id in created_users:
                try:
                    response = await client.delete(f"{endpoint}/{user_id}")
                    response.raise_for_status()
                except httpx.HTTPError:
                    print(f"Check synthetic Auth user {user_id}")
            raise
        if replace:
            failed = []
            retained = set(users.values())
            for user_id in old_users:
                if user_id in retained:
                    continue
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
