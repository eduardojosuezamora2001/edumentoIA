from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, insert, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.tenancy.models import (
    EducationalCircuit,
    GoverningOrganization,
    Institution,
    InstitutionCircuitAssignment,
    RegionalEducationDirectorate,
)


def test_mep_territorial_migration():
    settings = get_settings()
    if not settings.database_url or settings.app_env not in ("local", "test"):
        pytest.skip("Validation requires a PostgreSQL local or test DATABASE_URL")

    url = make_url(settings.database_url)
    if url.host not in ("localhost", "127.0.0.1", "::1"):
        hostname = urlparse(settings.supabase_url or "").hostname
        assert hostname, "SUPABASE_URL is required to verify the test target"
        project = hostname.split(".")[0]
        assert project in (url.host or "") or project in (url.username or "")

    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[1] / "alembic")
    )
    scripts = ScriptDirectory.from_config(config)
    revision = scripts.get_revision("9d7e2b4a6f31")
    assert revision is not None
    schema = f"test_mep_{uuid4().hex}"
    engine = create_engine(url, connect_args={"connect_timeout": 8})
    try:
        with engine.connect() as conn, conn.begin() as transaction:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            conn.execute(text(f'SET LOCAL search_path TO "{schema}", pg_catalog'))
            for table in ("governing_organizations", "institutions"):
                conn.execute(
                    text(
                        f"CREATE TABLE {table} (LIKE public.{table} INCLUDING CONSTRAINTS)"
                    )
                )

            mep, other_mep, ina = uuid4(), uuid4(), uuid4()
            for org, kind in ((mep, "MEP"), (other_mep, "MEP"), (ina, "INA")):
                conn.execute(
                    insert(GoverningOrganization).values(
                        id=org,
                        name="Organización ficticia",
                        evidence_ref="fixture",
                        organization_type=kind,
                    )
                )
            school, college, other_school = uuid4(), uuid4(), uuid4()
            for center, org, kind in (
                (school, mep, "school"),
                (college, mep, "college"),
                (other_school, other_mep, "school"),
            ):
                conn.execute(
                    insert(Institution).values(
                        id=center,
                        governing_organization_id=org,
                        institution_type=kind,
                        name="Centro ficticio",
                        creation_key=uuid4(),
                        created_by=uuid4(),
                        jurisdiction="preexistente",
                    )
                )

            with Operations.context(MigrationContext.configure(conn)):
                revision.module.upgrade()

            assert conn.execute(select(Institution.jurisdiction)).scalars().all() == [
                "preexistente",
                "preexistente",
                "preexistente",
            ]
            assert conn.execute(select(InstitutionCircuitAssignment.id)).all() == []

            def reject(statement, constraint):
                with pytest.raises(IntegrityError) as failure, conn.begin_nested():
                    conn.execute(statement)
                assert failure.value.orig.diag.constraint_name == constraint

            dre1, dre2 = uuid4(), uuid4()
            for regional_id, code in ((dre1, "DEMO-N"), (dre2, "DEMO-S")):
                conn.execute(
                    insert(RegionalEducationDirectorate).values(
                        id=regional_id,
                        organization_id=mep,
                        code=code,
                        name="Regional ficticia",
                    )
                )
            reject(
                insert(RegionalEducationDirectorate).values(
                    organization_id=ina, code="DEMO", name="Regional inválida"
                ),
                "fk_regional_directorate_mep",
            )

            circuit1, circuit2 = uuid4(), uuid4()
            for circuit, regional_id in ((circuit1, dre1), (circuit2, dre2)):
                conn.execute(
                    insert(EducationalCircuit).values(
                        id=circuit,
                        organization_id=mep,
                        regional_directorate_id=regional_id,
                        code="01",
                        name="Circuito ficticio",
                    )
                )
            reject(
                insert(EducationalCircuit).values(
                    organization_id=other_mep,
                    regional_directorate_id=dre1,
                    code="02",
                    name="Circuito inválido",
                ),
                "fk_educational_circuit_directorate",
            )

            start = datetime(2025, 1, 1, tzinfo=UTC)
            change = datetime(2026, 1, 1, tzinfo=UTC)

            def assignment(center, circuit, begins, ends=None, org=mep):
                return insert(InstitutionCircuitAssignment).values(
                    institution_id=center,
                    circuit_id=circuit,
                    organization_id=org,
                    starts_at=begins,
                    ends_at=ends,
                )

            conn.execute(assignment(school, circuit1, start, change))
            conn.execute(assignment(school, circuit2, change))
            conn.execute(assignment(college, circuit1, start))
            reject(
                assignment(school, circuit2, start), "excl_institution_circuit_period"
            )
            reject(
                assignment(college, circuit2, change), "excl_institution_circuit_period"
            )
            reject(
                assignment(college, circuit2, change, start),
                "ck_circuit_assignment_dates",
            )
            reject(
                assignment(other_school, circuit1, start),
                "fk_circuit_assignment_institution",
            )
            reject(
                assignment(other_school, circuit1, start, org=other_mep),
                "fk_circuit_assignment_circuit",
            )
            assert len(conn.execute(select(InstitutionCircuitAssignment.id)).all()) == 3

            security = conn.execute(
                text("""
                    SELECT c.relrowsecurity, NOT EXISTS (
                        SELECT 1 FROM aclexplode(c.relacl) acl
                        WHERE acl.grantee IN (0, 'anon'::regrole::oid,
                            'authenticated'::regrole::oid, 'service_role'::regrole::oid)
                    )
                    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = :schema AND c.relkind = 'r'
                    AND c.relname IN ('regional_education_directorates',
                        'educational_circuits', 'institution_circuit_assignments')
                """),
                {"schema": schema},
            ).all()
            assert security == [(True, True)] * 3
            transaction.rollback()
    finally:
        engine.dispose()
