import asyncio
import uuid
from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.academic import catalog_repository, catalog_service, schedule
from app.academic import models as a
from app.academic import schemas as s
from app.academic import service as academic
from app.academic.catalog_policy import cycles_for, validate_item_scope
from app.core.config import get_settings
from app.documents_rag import models as d
from app.documents_rag import storage
from app.identity_access.models import (
    InstitutionMembership,
    InstitutionMembershipRole,
    OrganizationMembership,
    OrganizationMembershipRole,
    Profile,
    Role,
    now_utc,
)
from app.students import models as students
from app.tenancy.models import GoverningOrganization, Institution


def test_catalog_cycle_policy_distinguishes_types():
    assert cycles_for("MEP")["mep_cycle_1"] == (1, 2, 3)
    for organization_type in ("INA", "PRIVATE", "OTHER"):
        assert cycles_for(organization_type) == {}
        validate_item_scope(organization_type, None, None)
        with pytest.raises(HTTPException, match="Invalid educational cycle"):
            validate_item_scope(organization_type, "mep_cycle_1", 1)
    with pytest.raises(HTTPException, match="requires an educational cycle"):
        validate_item_scope("MEP", None, 1)


def test_catalog_classroom_lifecycle_on_local_postgres(monkeypatch):
    url = get_settings().database_url
    if not url or make_url(url).host not in ("localhost", "127.0.0.1", "::1"):
        pytest.skip("Requires a migrated local PostgreSQL test database")

    uploads = {}

    async def upload(key, payload):
        uploads[key] = payload

    monkeypatch.setattr(storage, "upload", upload)

    async def scenario(engine):
        async with engine.connect() as conn, conn.begin() as transaction:
            factory = async_sessionmaker(
                conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
            )
            async with factory.begin() as session:
                manager = Profile(id=uuid.uuid4(), email="manager@catalog.example")
                teacher = Profile(id=uuid.uuid4(), email="teacher@catalog.example")
                other_teacher = Profile(id=uuid.uuid4(), email="other@catalog.example")
                orgs = [
                    GoverningOrganization(
                        name=name,
                        organization_type="OTHER",
                        status="active",
                        evidence_ref="test",
                    )
                    for name in ("Catalog source", "Unrelated organization")
                ]
                session.add_all([manager, teacher, other_teacher, *orgs])
                orgs[0].organization_type = "MEP"
                await session.flush()
                institutions = [
                    Institution(
                        name=org.name,
                        institution_type="test",
                        status="active",
                        governing_organization_id=org.id,
                        created_by=manager.id,
                        creation_key=uuid.uuid4(),
                    )
                    for org in orgs
                ]
                authority = OrganizationMembership(
                    organization_id=orgs[0].id,
                    user_id=manager.id,
                    verified_at=now_utc(),
                )
                session.add_all([*institutions, authority])
                await session.flush()
                roles = {
                    (role.scope_type, role.name): role.id
                    for role in (await session.scalars(select(Role))).all()
                }
                session.add(
                    OrganizationMembershipRole(
                        membership_id=authority.id,
                        role_id=roles["organization", "authority"],
                    )
                )
                school, unrelated = (item.id for item in institutions)
                organization, other_org = (org.id for org in orgs)
                members = []
                for institution, profile, role in (
                    (school, manager, "director"),
                    (unrelated, manager, "director"),
                    (school, teacher, "teacher"),
                    (school, other_teacher, "teacher"),
                ):
                    member = InstitutionMembership(
                        institution_id=institution, user_id=profile.id, status="active"
                    )
                    session.add(member)
                    await session.flush()
                    session.add(
                        InstitutionMembershipRole(
                            membership_id=member.id, role_id=roles["institution", role]
                        )
                    )
                    members.append(member.id)
                plan = d.Document(
                    institution_id=school,
                    owner_id=manager.id,
                    title="Math plan",
                    scope="official",
                    provenance="test",
                    license="test",
                )
                session.add(plan)
                await session.flush()
                versions = [
                    d.Version(
                        institution_id=school,
                        document_id=plan.id,
                        number=number,
                        checksum=f"test{number}",
                        object_key=f"{plan.id}/{number}.pdf",
                        size=100,
                        status=status,
                    )
                    for number, status in (
                        (1, "published"),
                        (2, "published"),
                        (3, "approved"),
                    )
                ]
                session.add_all(versions)
                await session.flush()
                first, second, draft = (version.id for version in versions)

            async def create(resource, **data):
                async with factory() as session:
                    return await academic.create(
                        session, manager.id, school, resource, data
                    )

            async def call(operation, *args):
                async with factory() as session:
                    return await operation(session, *args)

            item = await call(
                catalog_service.create_item,
                manager.id,
                organization,
                s.CatalogItemIn(
                    code="MAT",
                    name="Math",
                    kind="subject",
                    reference=s.CatalogReferenceIn(level_position=9, version_id=first),
                ),
            )
            with pytest.raises(HTTPException, match="Permission denied"):
                await call(
                    catalog_service.create_item,
                    manager.id,
                    other_org,
                    s.CatalogItemIn(code="MAT", name="Math", kind="subject"),
                )
            with pytest.raises(HTTPException, match="Published official source"):
                await call(
                    catalog_service.set_default,
                    manager.id,
                    organization,
                    item.id,
                    s.CatalogReferenceIn(level_position=9, version_id=draft),
                )
            program = await create(
                "programs",
                code="III",
                name="Third cycle",
                kind="formal",
                modality="onsite",
                organization_mode="section_based",
                duration_unit="period",
                duration_value=1,
                status="active",
            )
            grade = await create(
                "levels", program_id=program.id, name="Ninth grade", position=9
            )
            today = now_utc().date()
            period = await create(
                "periods",
                program_id=program.id,
                name="Term",
                starts_on=today,
                ends_on=today + timedelta(days=5),
                status="active",
            )
            campus = await create("campuses", code="MAIN", name="Campus")
            sections = [
                await create(
                    "sections",
                    program_id=program.id,
                    period_id=period.id,
                    level_id=grade.id,
                    code=code,
                    name=code,
                    status="active",
                )
                for code in ("9-3", "9-4")
            ]
            local = await create("subjects", code="MAT", name="Matemáticas")
            adoption = s.CatalogAdoptionIn(
                item_id=item.id,
                program_id=program.id,
                level_id=grade.id,
                existing_subject_id=local.id,
            )
            with pytest.raises(HTTPException, match="Catalog item unavailable"):
                await call(catalog_service.adopt, manager.id, unrelated, adoption)
            adopted = await call(catalog_service.adopt, manager.id, school, adoption)
            assert adopted.subject_id == local.id
            async with factory() as session:
                assert (
                    await session.execute(catalog_repository.teaching_options(school))
                ).one().id == adopted.id
                assert (
                    len(
                        (
                            await session.execute(
                                catalog_repository.teacher_options(school)
                            )
                        ).all()
                    )
                    == 2
                )
            async with factory.begin() as session:
                student = students.Student()
                session.add(student)
                await session.flush()
                record = students.StudentInstitutionRecord(
                    institution_id=school,
                    student_id=student.id,
                    display_name="Test student",
                )
                session.add(record)
                await session.flush()
                session.add(
                    students.SectionMembership(
                        institution_id=school,
                        section_id=sections[0].id,
                        record_id=record.id,
                        period_id=period.id,
                        assigned_by=manager.id,
                        reason="test",
                        group_choices={"optional": [], "excluded": []},
                    )
                )

            def request(index, member):
                return s.CatalogClassroomIn(
                    program_subject_id=adopted.id,
                    section_id=sections[index].id,
                    campus_id=campus.id,
                    membership_id=member,
                    capacity=25,
                )

            initial = await call(
                catalog_service.assign_classroom,
                manager.id,
                school,
                request(0, members[2]),
            )
            assert initial.version_id == first
            assert (
                await call(
                    catalog_service.assign_classroom,
                    manager.id,
                    school,
                    request(0, members[2]),
                )
                == initial
            )
            with pytest.raises(
                HTTPException, match="Active teaching assignment required"
            ):
                await call(
                    catalog_service.classroom_reference,
                    other_teacher.id,
                    school,
                    initial.group_id,
                )
            with pytest.raises(HTTPException, match="Teacher role required"):
                await call(
                    catalog_service.assign_classroom,
                    manager.id,
                    school,
                    request(1, members[0]),
                )
            async with factory() as session:
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(a.Group)
                        .where(a.Group.institution_id == school)
                    )
                    == 1
                )
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(students.Enrollment)
                        .where(students.Enrollment.group_id == initial.group_id)
                    )
                    == 1
                )
            await call(
                catalog_service.set_default,
                manager.id,
                organization,
                item.id,
                s.CatalogReferenceIn(level_position=9, version_id=second),
            )
            shared = await call(
                catalog_service.assign_classroom,
                manager.id,
                school,
                request(0, members[3]),
            )
            future = await call(
                catalog_service.assign_classroom,
                manager.id,
                school,
                request(1, members[3]),
            )
            assert shared.group_id == initial.group_id and shared.version_id == first
            assert future.group_id != initial.group_id and future.version_id == second
            _, source = await call(
                catalog_service.classroom_reference,
                teacher.id,
                school,
                initial.group_id,
            )
            assert source is not None and source[0].id == first

            async def publish(actor, org, position, title, item_id=item.id):
                return await call(
                    catalog_service.publish_regulation,
                    actor,
                    org,
                    item_id,
                    position,
                    s.CatalogRegulationIn(title=title, evidence_ref="Reference 123"),
                    b"%PDF-1.7\n%%EOF",
                )

            with pytest.raises(HTTPException, match="Permission denied"):
                await publish(teacher.id, organization, 9, "Denied")
            with pytest.raises(HTTPException, match="Permission denied"):
                await publish(manager.id, other_org, 9, "Denied")
            async with factory.begin() as session:
                membership = await session.get(OrganizationMembership, authority.id)
                assert membership is not None
                membership.jurisdiction = "regional"
            with pytest.raises(HTTPException, match="Outside delegated jurisdiction"):
                await publish(manager.id, organization, 9, "Denied")
            async with factory.begin() as session:
                membership = await session.get(OrganizationMembership, authority.id)
                assert membership is not None
                membership.jurisdiction = None
            ninth = await publish(manager.id, organization, 9, "First publication")
            eighth = await publish(manager.id, organization, 8, "Another level")
            assert eighth.number == 1
            duplicate = await publish(manager.id, organization, 9, "First publication")
            assert duplicate.id == ninth.id
            assert len(uploads) == 2
            revised = await publish(manager.id, organization, 9, "Second publication")
            assert revised.number == 2
            for teacher_id, classroom in (
                (teacher.id, initial.group_id),
                (other_teacher.id, future.group_id),
            ):
                publisher, current = await call(
                    catalog_service.classroom_regulation, teacher_id, school, classroom
                )
                assert publisher == organization and current.id == revised.id
            with pytest.raises(
                HTTPException, match="Active teaching assignment required"
            ):
                await call(
                    catalog_service.classroom_regulation,
                    teacher.id,
                    school,
                    future.group_id,
                )
            _, current = await call(
                catalog_service.adopted_regulation, manager.id, school, adopted.id
            )
            assert current.id == revised.id
            assert await call(
                catalog_service.adopted_regulation, manager.id, unrelated, adopted.id
            ) == (None, None)
            async with factory() as session:
                assert await session.get(a.CatalogRegulation, ninth.id)
                original = await session.get(a.CatalogClassroom, initial.group_id)
                assert original is not None and original.version_id == first

            course = await call(
                catalog_service.create_item,
                manager.id,
                organization,
                s.CatalogItemIn(code="WEB", name="Web development", kind="course"),
            )
            training = await create(
                "programs",
                code="TRAIN",
                name="Training",
                kind="independent",
                modality="online",
                organization_mode="course_based",
                allow_direct_enrollment=True,
                duration_unit="week",
                duration_value=8,
                status="active",
            )
            course_period = await create(
                "periods",
                program_id=training.id,
                name="Term",
                starts_on=today,
                ends_on=today + timedelta(days=20),
                status="active",
            )
            direct = await call(
                catalog_service.adopt,
                manager.id,
                school,
                s.CatalogAdoptionIn(item_id=course.id, program_id=training.id),
            )
            without_plan = await call(
                catalog_service.assign_classroom,
                manager.id,
                school,
                s.CatalogClassroomIn(
                    program_subject_id=direct.id,
                    period_id=course_period.id,
                    code="WEB-1",
                    campus_id=campus.id,
                    membership_id=members[2],
                    capacity=25,
                ),
            )
            assert without_plan.version_id is None
            snapshot, source = await call(
                catalog_service.classroom_reference,
                teacher.id,
                school,
                without_plan.group_id,
            )
            assert snapshot is not None and source is None

            with pytest.raises(HTTPException, match="Invalid educational cycle"):
                await call(
                    catalog_service.create_item,
                    manager.id,
                    organization,
                    s.CatalogItemIn(
                        code="BAD",
                        name="Wrong scope",
                        kind="subject",
                        cycle_code="mep_cycle_1",
                        grade_position=9,
                    ),
                )
            classified = await call(
                catalog_service.create_item,
                manager.id,
                organization,
                s.CatalogItemIn(
                    code="TECH",
                    name="Technical education",
                    kind="specialty",
                    cycle_code="mep_cycle_3",
                    reference=s.CatalogReferenceIn(version_id=first, level_position=0),
                ),
            )
            other_grade = await create(
                "levels", program_id=program.id, name="Tenth grade", position=10
            )
            with pytest.raises(HTTPException, match="outside the catalog cycle"):
                await call(
                    catalog_service.adopt,
                    manager.id,
                    school,
                    s.CatalogAdoptionIn(
                        item_id=classified.id,
                        program_id=program.id,
                        level_id=other_grade.id,
                    ),
                )
            classified_adoption = await call(
                catalog_service.adopt,
                manager.id,
                school,
                s.CatalogAdoptionIn(
                    item_id=classified.id, program_id=program.id, level_id=grade.id
                ),
            )
            with pytest.raises(HTTPException, match="outside the catalog cycle"):
                await create(
                    "program-subjects",
                    subject_id=classified_adoption.subject_id,
                    program_id=program.id,
                    level_id=other_grade.id,
                )
            with pytest.raises(
                HTTPException, match="invalidate an adopted catalog item"
            ):
                await call(
                    academic.update,
                    manager.id,
                    school,
                    "levels",
                    grade.id,
                    {
                        "program_id": program.id,
                        "cycle_id": None,
                        "name": "Ninth grade",
                        "position": 13,
                    },
                )
            with pytest.raises(HTTPException, match="outside the catalog cycle"):
                await publish(
                    manager.id, organization, 10, "Wrong grade", classified.id
                )
            cycle_pdf = await publish(
                manager.id, organization, 0, "Third cycle scope", classified.id
            )
            _, cycle_regulation = await call(
                catalog_service.adopted_regulation,
                manager.id,
                school,
                classified_adoption.id,
            )
            assert cycle_regulation.id == cycle_pdf.id
            exact_pdf = await publish(
                manager.id, organization, 9, "Ninth grade scope", classified.id
            )
            _, exact_regulation = await call(
                catalog_service.adopted_regulation,
                manager.id,
                school,
                classified_adoption.id,
            )
            assert exact_regulation.id == exact_pdf.id

            data = s.CatalogItemWithRegulationIn(
                code="ESP",
                name="Spanish",
                kind="subject",
                cycle_code="mep_cycle_1",
                grade_position=1,
                level_position=1,
                evidence_ref="MEP fixture",
            )
            payload = b"%PDF-1.7\n%%EOF"
            created = await call(
                catalog_service.create_item_with_regulation,
                manager.id,
                organization,
                data,
                payload,
            )
            async with factory() as session:
                publication = await catalog_service.current_regulation(
                    session, created.id, (1,)
                )
                assert publication is not None
                assert (
                    uploads[
                        catalog_service.regulation_key(organization, publication.id)
                    ]
                    == payload
                )

            async def fail_upload(*_args):
                raise HTTPException(502, "Storage unavailable")

            async def remove(key):
                uploads.pop(key, None)

            monkeypatch.setattr(storage, "upload", fail_upload)
            monkeypatch.setattr(storage, "remove", remove)
            with pytest.raises(HTTPException, match="Storage unavailable"):
                await call(
                    catalog_service.create_item_with_regulation,
                    manager.id,
                    organization,
                    data.model_copy(update={"code": "FAILED"}),
                    payload,
                )
            async with factory() as session:
                assert (
                    await session.scalar(
                        catalog_repository.organization_items(organization).where(
                            a.OrganizationAcademicItem.code == "FAILED"
                        )
                    )
                    is None
                )
            batch = s.SectionAssignmentsIn(
                section_id=sections[0].id,
                campus_id=campus.id,
                membership_id=members[2],
                capacity=25,
                program_subject_ids={adopted.id, classified_adoption.id},
            )
            assigned = await call(
                catalog_service.assign_section, manager.id, school, batch
            )
            assert len(assigned) == 2
            assert initial.group_id in {entry.group_id for entry in assigned}
            first, second = assigned
            proposed = schedule.BlockIn(
                assignment_id=first.assignment_id,
                weekday=0,
                start_minute=420,
                end_minute=465,
            )
            saved_block = await call(schedule.save_block, manager.id, school, proposed)
            with pytest.raises(HTTPException, match="overlaps"):
                await call(
                    schedule.save_block,
                    manager.id,
                    school,
                    proposed.model_copy(update={"assignment_id": second.assignment_id}),
                )
            safe = proposed.model_copy(
                update={
                    "assignment_id": second.assignment_id,
                    "start_minute": 480,
                    "end_minute": 525,
                }
            )
            await call(schedule.save_block, manager.id, school, safe)
            own = await call(schedule.read_schedule, teacher.id, school, False)
            assert len(own.blocks) == 2
            another = await call(
                schedule.read_schedule, other_teacher.id, school, False
            )
            assert not another.blocks
            template_row = schedule.TemplateRow(
                id=uuid.uuid4(), kind="class", start_minute=420, end_minute=465
            )
            await call(
                schedule.save_template,
                manager.id,
                school,
                schedule.TemplateIn(rows=[template_row]),
            )
            moved_row = template_row.model_copy(
                update={"start_minute": 425, "end_minute": 470}
            )
            await call(
                schedule.save_template,
                manager.id,
                school,
                schedule.TemplateIn(rows=[moved_row]),
            )
            own = await call(schedule.read_schedule, teacher.id, school, False)
            assert own.rows == [moved_row]
            assert (
                next(
                    block for block in own.blocks if block.id == saved_block.id
                ).start_minute
                == 425
            )
            with pytest.raises(HTTPException, match="configured class slot"):
                await call(schedule.save_block, manager.id, school, proposed)
            await call(schedule.remove_block, manager.id, school, saved_block.id)
            await transaction.rollback()

    async def run():
        engine = create_async_engine(url)
        try:
            await scenario(engine)
        finally:
            await engine.dispose()

    asyncio.run(run())
