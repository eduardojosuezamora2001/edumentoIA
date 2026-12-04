"""Replace shared staff accounts only in the registered eduMentor demo pilot."""

import argparse
import asyncio
import getpass
import sys
from urllib.parse import urlparse

from sqlalchemy import select, text
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.core.database import create_session_factory
from app.identity_access.models import (
    DirectorAssignment,
    InstitutionMembership,
    Profile,
    now_utc,
)
from app.tenancy.models import (
    DirectorTransfer,
    EducationalCircuit,
    Institution,
    InstitutionCircuitAssignment,
    RegionalEducationDirectorate,
)
from app.tenancy.repository import audit, institution_membership
from app.tenancy.staff_access import member_roles, staff_access
from app.tenancy.territorial_policy import (
    effective_assignment,
    require_institution_authority,
)
from scripts.create_demo_auth_users import create_users
from scripts.seed_mep_territorial_demo import (
    ORG,
    PILOT_CENTERS,
    PROJECT,
    SOURCE,
    add_team,
    profile_id,
)
from scripts.territorial_demo_names import CENTERS, PROFILES, center_name, staff_aliases

STAFF_NAMES = {
    ("CENTRAL", True): ("Mónica Araya León", PROFILES["administrator-b"]),
    ("NORTE", False): ("Andrés Vega Salas", "Carolina Rojas Mora"),
    ("NORTE", True): ("Andrea León Vega", "Mauricio Vargas Soto"),
    ("SUR", False): ("Pablo Solano Montero", "Isabel Chaves Ureña"),
    ("SUR", True): ("Marcela Alfaro Castro", "Esteban Méndez Salas"),
    ("CARIBE", False): ("Ricardo Gómez Vega", "Patricia Mora Jiménez"),
    ("CARIBE", True): ("Verónica Chaves Salas", "Felipe Castro León"),
    ("PACIFICO", False): ("Eduardo Alvarado Soto", "Marta Salas Vega"),
    ("PACIFICO", True): ("Daniela Vargas Alfaro", "Rodrigo Montero Mora"),
}


def email_for(alias):
    return alias + "@edumentor.example.test"


async def centers(session, *, lock: bool = False):
    query = (
        select(Institution, RegionalEducationDirectorate.code, EducationalCircuit.code)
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
            Institution.status == "active",
            RegionalEducationDirectorate.source_ref == SOURCE,
            EducationalCircuit.source_ref == SOURCE,
            effective_assignment(),
        )
        .order_by(RegionalEducationDirectorate.code, EducationalCircuit.code)
    )
    if lock:
        query = query.with_for_update(of=Institution)
    found = {}
    for institution, region, circuit in await session.execute(query):
        suffix = region.removeprefix("DEMO-")
        school = circuit == "DEMO-02"
        key = (suffix, school)
        if (
            suffix not in CENTERS
            or circuit not in ("DEMO-01", "DEMO-02")
            or key in found
            or institution.name != center_name(suffix, school)
        ):
            raise RuntimeError("Unexpected center in the territorial pilot")
        found[key] = institution.id
    if set(found) != {
        (suffix, school) for suffix in CENTERS for school in (False, True)
    }:
        raise RuntimeError("Expected all ten demo centers")
    if (found["CENTRAL", False], found["CENTRAL", True]) != PILOT_CENTERS:
        raise RuntimeError("Unexpected original pilot center identifiers")
    return found


async def check_current_centers(session, targets):
    actor = await profile_id(session, "authority-a")
    original = await profile_id(session, "director")
    for key, institution in targets.items():
        await require_institution_authority(
            session, actor, institution, "institutions:assign_director"
        )
        if not (await staff_access(session, actor, institution)).central:
            raise RuntimeError("Central staff permission is required")
        director_id = (
            await session.execute(
                select(Profile.id).where(
                    Profile.email == email_for(staff_aliases(*key)[0])
                )
            )
        ).scalar_one_or_none()
        current = await session.scalar(
            select(DirectorAssignment)
            .where(
                DirectorAssignment.institution_id == institution,
                DirectorAssignment.ends_at.is_(None),
            )
            .with_for_update()
        )
        if current is None:
            raise RuntimeError("Demo center does not have an active director")
        member = await session.get(InstitutionMembership, current.membership_id)
        if (
            member is None
            or member.status != "active"
            or member.user_id not in {original, director_id}
            or await member_roles(session, member.id) != {"director"}
        ):
            raise RuntimeError("Unexpected active director or additional roles")
        pending = await session.scalar(
            select(DirectorTransfer.id)
            .where(
                DirectorTransfer.institution_id == institution,
                DirectorTransfer.status.in_(
                    ("awaiting_acceptance", "awaiting_approval", "approved")
                ),
                DirectorTransfer.expires_at > now_utc(),
            )
            .limit(1)
        )
        if pending is not None:
            raise RuntimeError("An existing director transfer must be resolved first")
    return actor, original


async def provision(factory, password: str):
    names = {
        email_for(alias): name
        for key, display_names in STAFF_NAMES.items()
        for alias, name in zip(staff_aliases(*key), display_names, strict=True)
        if alias not in PROFILES
    }
    query = text(
        "SELECT id FROM auth.users WHERE lower(email) = :email AND email_confirmed_at IS NOT NULL"
    )
    async with factory() as session:
        missing = [
            email
            for email in names
            if await session.scalar(query, {"email": email}) is None
        ]
    if missing:
        await create_users(PROJECT, password, tuple(missing))
    async with factory.begin() as session:
        for email, name in names.items():
            auth_id = await session.scalar(query, {"email": email})
            if auth_id is None:
                raise RuntimeError(f"Missing confirmed demo account: {email}")
            profile = await session.get(Profile, auth_id)
            if profile is None:
                session.add(Profile(id=auth_id, email=email, display_name=name))
            elif profile.email == email and profile.display_name in (None, name):
                profile.display_name = name
            else:
                raise RuntimeError(f"Unexpected existing demo account profile: {email}")
    return len(missing)


async def replace_staff(factory):
    replacements = 0
    revoked = 0
    async with factory.begin() as session:
        await session.execute(text("SELECT pg_advisory_xact_lock(20261126, 5)"))
        targets = await centers(session, lock=True)
        actor, original = await check_current_centers(session, targets)
        old_admin = await profile_id(session, "administrator-b")
        for key, institution in targets.items():
            director_alias, admin_alias = staff_aliases(*key)
            previous = await institution_membership(
                session, institution, original, lock=True
            )
            if (
                director_alias != "director"
                and previous is not None
                and previous.status == "active"
            ):
                assignment = await session.scalar(
                    select(DirectorAssignment).where(
                        DirectorAssignment.institution_id == institution,
                        DirectorAssignment.membership_id == previous.id,
                        DirectorAssignment.ends_at.is_(None),
                    )
                )
                if assignment is None or await member_roles(session, previous.id) != {
                    "director"
                }:
                    raise RuntimeError("Unexpected prior director membership")
                assignment.ends_at = now_utc()
                previous.status = "revoked"
                audit(
                    session,
                    actor,
                    "demo.director_replaced",
                    organization_id=ORG,
                    institution_id=institution,
                    target_id=assignment.id,
                    reason=SOURCE,
                )
                await session.flush()
                replacements += 1
            if admin_alias != "administrator-b":
                duplicate = await institution_membership(
                    session, institution, old_admin, lock=True
                )
                if duplicate is not None and duplicate.status == "active":
                    if await member_roles(session, duplicate.id) != {"administrator"}:
                        raise RuntimeError(
                            "Unexpected additional roles on the shared demo account"
                        )
                    duplicate.status = "revoked"
                    audit(
                        session,
                        actor,
                        "demo.admin_membership_revoked",
                        organization_id=ORG,
                        institution_id=institution,
                        target_id=duplicate.id,
                        reason=SOURCE,
                    )
                    revoked += 1
        await session.flush()
        for key, institution in targets.items():
            director_alias, admin_alias = staff_aliases(*key)
            await add_team(
                session,
                institution,
                await profile_id(session, director_alias),
                await profile_id(session, admin_alias),
                None,
                actor,
            )
            await session.flush()
            print(
                center_name(*key),
                email_for(director_alias),
                email_for(admin_alias),
                sep=" | ",
            )
    return replacements, revoked


async def run(apply: bool, password: str | None):
    settings = get_settings()
    url = make_url(settings.database_url or "")
    if (
        settings.app_env != "local"
        or urlparse(settings.supabase_url or "").hostname != f"{PROJECT}.supabase.co"
        or not (
            (url.username or "").endswith(f".{PROJECT}")
            or url.host == f"db.{PROJECT}.supabase.co"
        )
    ):
        raise RuntimeError("The configured eduMentor pilot connection is required")
    factory = create_session_factory()
    async with factory() as session:
        targets = await centers(session)
        await check_current_centers(session, targets)
    if not apply:
        for key in targets:
            print(
                center_name(*key),
                *(email_for(alias) for alias in staff_aliases(*key)),
                sep=" | ",
            )
        return
    if password is None:
        raise RuntimeError("A temporary password is required for new demo users")
    created = await provision(factory, password)
    directors, administrators = await replace_staff(factory)
    print(
        f"{created} new Auth accounts, {directors} director replacements, {administrators} duplicate administrative memberships revoked."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    password = getpass.getpass("Temporary demo password: ") if args.apply else None
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(run(args.apply, password))


if __name__ == "__main__":
    main()
