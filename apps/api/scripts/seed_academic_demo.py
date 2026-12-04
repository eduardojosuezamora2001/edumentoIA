"""Seed deterministic demo curriculum data into one authorized institution.

Run from apps/api only after the institutional and academic Alembic migrations
have been applied. This script never creates users, organizations, or roles.
"""

import argparse
import asyncio
import json
import uuid
from collections.abc import Sequence
from datetime import date
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import inspect, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.academic import models
from app.core.config import get_settings
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    Role,
)
from app.tenancy.models import AuditEvent, Institution

DEMO_NAMESPACE = uuid.UUID("baaaefb2-25a3-4d74-b03e-274fca7a080c")
REQUIRED_TABLES = {
    "profiles",
    "roles",
    "role_permissions",
    "institutions",
    "institution_memberships",
    "institution_membership_roles",
    "institution_campuses",
    "education_programs",
    "program_levels",
    "subjects",
    "program_subjects",
    "academic_periods",
    "course_offerings",
    "class_groups",
    "teaching_assignments",
    "administrative_audit_events",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--institution-id", required=True, type=uuid.UUID)
    parser.add_argument("--actor-id", required=True, type=uuid.UUID)
    parser.add_argument(
        "--confirm-project-ref",
        required=True,
        help="Must match the project ref derived from SUPABASE_URL and DATABASE_URL.",
    )
    parser.add_argument(
        "--teacher-membership-id",
        action="append",
        default=[],
        type=uuid.UUID,
        help="Active teacher membership to assign; may be repeated.",
    )
    return parser.parse_args()


def project_ref_from_settings() -> str:
    settings = get_settings()
    if not settings.database_url or not settings.supabase_url:
        raise SystemExit("DATABASE_URL and SUPABASE_URL are required")
    api_host = urlparse(settings.supabase_url).hostname or ""
    database_host = urlparse(settings.database_url).hostname or ""
    api_ref = api_host.split(".")[0]
    if not api_ref or api_ref not in database_host:
        raise SystemExit("DATABASE_URL does not match SUPABASE_URL project")
    return api_ref


def demo_id(institution_id: uuid.UUID, key: str) -> uuid.UUID:
    return uuid.uuid5(DEMO_NAMESPACE, f"{institution_id}:{key}")


async def require_schema(session: AsyncSession) -> None:
    tables = await session.run_sync(lambda sync: set(inspect(sync).get_table_names()))
    missing = sorted(REQUIRED_TABLES - tables)
    if missing:
        raise SystemExit(
            "Required tables are missing; apply reviewed migrations first: "
            + ", ".join(missing)
        )


async def upsert_demo(
    session: AsyncSession,
    model: type,
    item_id: uuid.UUID,
    **values: Any,
) -> Any:
    item = await session.get(model, item_id)
    if item is None:
        item = model(id=item_id, **values)
        session.add(item)
        await session.flush()
        return item
    changed = [key for key, value in values.items() if getattr(item, key) != value]
    if changed:
        raise SystemExit(
            f"Deterministic demo record {item_id} has unexpected values: "
            + ", ".join(changed)
        )
    return item


async def verify_teacher_memberships(
    session: AsyncSession,
    institution_id: uuid.UUID,
    membership_ids: Sequence[uuid.UUID],
) -> None:
    if not membership_ids:
        return
    teacher_role_id = await session.scalar(
        select(Role.id).where(Role.scope_type == "institution", Role.name == "teacher")
    )
    if teacher_role_id is None:
        raise SystemExit(
            "The teacher role is missing; apply the academic migration first"
        )
    for membership_id in membership_ids:
        membership = await session.get(InstitutionMembership, membership_id)
        role = await session.get(
            InstitutionMembershipRole, (membership_id, teacher_role_id)
        )
        if (
            membership is None
            or membership.institution_id != institution_id
            or membership.status != "active"
            or role is None
        ):
            raise SystemExit(
                f"Membership {membership_id} must be an active teacher in this institution"
            )


async def seed(args: argparse.Namespace) -> dict[str, Any]:
    settings = get_settings()
    if settings.app_env not in {"local", "test"}:
        raise SystemExit("Demo seed is allowed only when APP_ENV is local or test")
    project_ref = project_ref_from_settings()
    if args.confirm_project_ref != project_ref:
        raise SystemExit("--confirm-project-ref does not match the configured project")

    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    ids: dict[str, Any] = {}
    try:
        async with session_factory.begin() as session:
            await require_schema(session)
            institution = await session.get(Institution, args.institution_id)
            if institution is None or institution.status != "active":
                raise SystemExit("Choose an existing active institution")
            await verify_teacher_memberships(
                session, args.institution_id, args.teacher_membership_id
            )
            await authorize_actor(session, args.actor_id, args.institution_id)

            institution_id = args.institution_id
            campus = await upsert_demo(
                session,
                models.Campus,
                demo_id(institution_id, "campus-main"),
                institution_id=institution_id,
                code="DEMO-CENTRAL",
                name="Sede Demo Central",
                status="active",
            )
            program = await upsert_demo(
                session,
                models.Program,
                demo_id(institution_id, "program-independent"),
                institution_id=institution_id,
                code="DEMO-WEB-01",
                name="Programa Demo de Desarrollo Web",
                description="Datos ficticios para pruebas funcionales.",
                kind="independent",
                modality="Presencial",
                duration_unit="week",
                duration_value=12,
                status="active",
            )
            level = await upsert_demo(
                session,
                models.Level,
                demo_id(institution_id, "level-foundations"),
                institution_id=institution_id,
                program_id=program.id,
                name="Fundamentos",
                position=1,
            )
            subjects = []
            for key, code, name in (
                ("html", "DEMO-HTML", "Fundamentos de HTML"),
                ("css", "DEMO-CSS", "Estilos con CSS"),
            ):
                subjects.append(
                    await upsert_demo(
                        session,
                        models.Subject,
                        demo_id(institution_id, f"subject-{key}"),
                        institution_id=institution_id,
                        code=code,
                        name=name,
                        status="active",
                    )
                )

            links = []
            for index, subject in enumerate(subjects, start=1):
                links.append(
                    await upsert_demo(
                        session,
                        models.ProgramSubject,
                        demo_id(institution_id, f"program-subject-{index}"),
                        institution_id=institution_id,
                        program_id=program.id,
                        level_id=level.id,
                        subject_id=subject.id,
                    )
                )

            period = await upsert_demo(
                session,
                models.Period,
                demo_id(institution_id, "period-2027-demo"),
                institution_id=institution_id,
                program_id=program.id,
                name="Período Demo 2027",
                starts_on=date(2027, 1, 11),
                ends_on=date(2027, 4, 4),
                status="planned",
            )
            groups = []
            for index, (link, code, capacity) in enumerate(
                zip(links, ("DEMO-G01", "DEMO-G02"), (24, 18), strict=True),
                start=1,
            ):
                offering = await upsert_demo(
                    session,
                    models.Offering,
                    demo_id(institution_id, f"offering-{index}"),
                    institution_id=institution_id,
                    program_subject_id=link.id,
                    program_id=program.id,
                    period_id=period.id,
                    status="planned",
                )
                groups.append(
                    await upsert_demo(
                        session,
                        models.Group,
                        demo_id(institution_id, f"group-{index}"),
                        institution_id=institution_id,
                        offering_id=offering.id,
                        campus_id=campus.id,
                        code=code,
                        capacity=capacity,
                        status="planned",
                    )
                )

            assignment_ids = []
            for teacher_index, membership_id in enumerate(
                args.teacher_membership_id, start=1
            ):
                for group_index, group in enumerate(groups, start=1):
                    assignment = await upsert_demo(
                        session,
                        models.TeachingAssignment,
                        demo_id(
                            institution_id,
                            f"assignment-{teacher_index}-{group_index}",
                        ),
                        institution_id=institution_id,
                        group_id=group.id,
                        membership_id=membership_id,
                        status="active",
                        assigned_by=args.actor_id,
                    )
                    assignment_ids.append(str(assignment.id))

            session.add(
                AuditEvent(
                    actor_id=args.actor_id,
                    institution_id=institution_id,
                    action="academic.demo_seeded",
                    target_id=program.id,
                    reason="Created deterministic fictional academic demo records",
                )
            )

            ids = {
                "institution_id": str(institution_id),
                "campus_id": str(campus.id),
                "program_id": str(program.id),
                "level_id": str(level.id),
                "subject_ids": [str(subject.id) for subject in subjects],
                "period_id": str(period.id),
                "group_ids": [str(group.id) for group in groups],
                "assignment_ids": assignment_ids,
            }
    finally:
        await engine.dispose()
    return ids


async def authorize_actor(
    session: AsyncSession, actor_id: uuid.UUID, institution_id: uuid.UUID
) -> None:
    from app.academic.service import require_manager

    await require_manager(session, actor_id, institution_id)


def main() -> None:
    args = parse_args()
    result = asyncio.run(seed(args))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
