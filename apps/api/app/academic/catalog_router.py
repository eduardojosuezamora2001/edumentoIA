import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic import (
    catalog_repository as repo,
)
from app.academic import (
    catalog_service as service,
)
from app.academic import exam_guidelines, oversight, schedule
from app.academic import (
    models as a,
)
from app.academic import (
    schemas as s,
)
from app.academic.catalog_policy import cycles_for
from app.core.config import get_settings
from app.core.database import get_session
from app.documents_rag import models as d
from app.documents_rag import storage
from app.identity_access.auth import CurrentUser, current_user
from app.identity_access.policies import require_organization
from app.tenancy.models import GoverningOrganization

router = APIRouter(prefix="/api/v1", tags=["academic-catalog"])
router.include_router(oversight.router)
router.include_router(exam_guidelines.router)
Session = Annotated[AsyncSession, Depends(get_session)]
User = Annotated[CurrentUser, Depends(current_user)]
OrganizationPath = "/organizations/{organization_id}/academic-catalog"
InstitutionPath = "/institutions/{institution_id}/academic-catalog"
OrganizationInstitutionCatalog = (
    "/organizations/{organization_id}/institutions/{institution_id}/academic-catalog"
)


@router.get(InstitutionPath + "/schedule", response_model=schedule.ScheduleOut)
async def get_schedule(
    institution_id: uuid.UUID, session: Session, user: User, manage: bool = False
):
    return await schedule.read_schedule(session, user.id, institution_id, manage)


@router.post(
    InstitutionPath + "/schedule", response_model=schedule.BlockOut, status_code=201
)
async def create_block(
    institution_id: uuid.UUID, data: schedule.BlockIn, session: Session, user: User
):
    block = await schedule.save_block(session, user.id, institution_id, data)
    return schedule.BlockOut.model_validate(block, from_attributes=True)


@router.delete(InstitutionPath + "/schedule/{block_id}", status_code=204)
async def delete_block(
    institution_id: uuid.UUID, block_id: uuid.UUID, session: Session, user: User
):
    await schedule.remove_block(session, user.id, institution_id, block_id)
    return Response(status_code=204)


@router.put(InstitutionPath + "/schedule/template", response_model=schedule.TemplateIn)
async def update_schedule_template(
    institution_id: uuid.UUID, data: schedule.TemplateIn, session: Session, user: User
):
    return await schedule.save_template(session, user.id, institution_id, data)


PDF_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "application/pdf": {"schema": {"type": "string", "format": "binary"}},
        },
    }
}


async def cycle_options(session: AsyncSession, organization_id: uuid.UUID):
    organization = await session.get(GoverningOrganization, organization_id)
    if organization is None:
        raise HTTPException(404, "Organization unavailable")
    return [
        s.CatalogCycleOption(code=code, grades=grades)
        for code, grades in cycles_for(organization.organization_type).items()
    ]


@router.get(OrganizationPath + "/cycles", response_model=list[s.CatalogCycleOption])
async def organization_cycles(organization_id: uuid.UUID, session: Session, user: User):
    await service.require_catalog_manager(session, user.id, organization_id)
    return await cycle_options(session, organization_id)


@router.get(InstitutionPath + "/cycles", response_model=list[s.CatalogCycleOption])
async def institution_cycles(institution_id: uuid.UUID, session: Session, user: User):
    organization = await service.institution_organization(
        session, user.id, institution_id
    )
    return await cycle_options(session, organization)


@router.get(OrganizationPath, response_model=list[s.CatalogItemOut])
async def list_items(organization_id: uuid.UUID, session: Session, user: User):
    await service.require_catalog_manager(session, user.id, organization_id)
    return (
        await session.scalars(
            repo.organization_items(organization_id).order_by(
                a.OrganizationAcademicItem.code
            )
        )
    ).all()


@router.post(OrganizationPath, response_model=s.CatalogItemOut, status_code=201)
async def create_item(
    organization_id: uuid.UUID, data: s.CatalogItemIn, session: Session, user: User
):
    return await service.create_item(session, user.id, organization_id, data)


@router.put(OrganizationPath + "/{item_id}", response_model=s.CatalogItemOut)
async def update_item(
    organization_id: uuid.UUID,
    item_id: uuid.UUID,
    data: s.CatalogItemDetails,
    session: Session,
    user: User,
):
    return await service.update_item(session, user.id, organization_id, item_id, data)


@router.delete(OrganizationPath + "/{item_id}", status_code=204)
async def delete_item(
    organization_id: uuid.UUID, item_id: uuid.UUID, session: Session, user: User
):
    await service.delete_item(session, user.id, organization_id, item_id)
    return Response(status_code=204)


@router.post(
    OrganizationPath + "/with-regulation",
    response_model=s.CatalogItemOut,
    status_code=201,
    openapi_extra=PDF_BODY,
)
async def create_item_with_regulation(
    organization_id: uuid.UUID,
    request: Request,
    session: Session,
    user: User,
    data: Annotated[s.CatalogItemWithRegulationIn, Query()],
):
    await service.require_catalog_manager(session, user.id, organization_id)
    payload = await regulation_payload(request, session, user.id, organization_id)
    return await service.create_item_with_regulation(
        session, user.id, organization_id, data, payload
    )


@router.get(OrganizationPath + "/sources", response_model=list[s.CatalogReferenceOut])
async def sources(organization_id: uuid.UUID, session: Session, user: User):
    await service.require_catalog_manager(session, user.id, organization_id)
    rows = (
        await session.execute(
            repo.published_sources(organization_id).order_by(
                d.Version.created_at.desc()
            )
        )
    ).all()
    return [
        s.CatalogReferenceOut(version_id=version.id, title=title, number=version.number)
        for version, title in rows
    ]


@router.get(
    OrganizationPath + "/{item_id}/references", response_model=list[s.CatalogDefaultOut]
)
async def defaults(
    organization_id: uuid.UUID, item_id: uuid.UUID, session: Session, user: User
):
    await service.require_catalog_manager(session, user.id, organization_id)
    ref = a.OrganizationAcademicReference
    rows = (
        await session.execute(
            select(ref.level_position, d.Version.id, d.Document.title, d.Version.number)
            .select_from(ref)
            .join(
                a.OrganizationAcademicItem, a.OrganizationAcademicItem.id == ref.item_id
            )
            .join(d.Version, d.Version.id == ref.version_id)
            .join(d.Document, d.Document.id == d.Version.document_id)
            .where(
                ref.item_id == item_id,
                a.OrganizationAcademicItem.organization_id == organization_id,
            )
            .order_by(ref.level_position)
        )
    ).all()
    return [
        s.CatalogDefaultOut(
            level_position=position, version_id=version, title=title, number=number
        )
        for position, version, title, number in rows
    ]


@router.put(OrganizationPath + "/{item_id}/references", status_code=204)
async def set_default(
    organization_id: uuid.UUID,
    item_id: uuid.UUID,
    data: s.CatalogReferenceIn,
    session: Session,
    user: User,
):
    await service.set_default(session, user.id, organization_id, item_id, data)


@router.get(OrganizationPath + "/publication-capability", response_model=bool)
async def publication_capability(
    organization_id: uuid.UUID, session: Session, user: User
):
    await service.require_catalog_manager(session, user.id, organization_id)
    try:
        await require_organization(
            session,
            user.id,
            organization_id,
            service.REGULATION_PERMISSION,
            jurisdiction=None,
        )
    except HTTPException as exc:
        if exc.status_code != 403:
            raise
        return False
    return True


@router.get(
    OrganizationPath + "/{item_id}/regulations",
    response_model=list[s.CatalogRegulationOut],
)
async def regulations(
    organization_id: uuid.UUID, item_id: uuid.UUID, session: Session, user: User
):
    await service.require_catalog_manager(session, user.id, organization_id)
    item = await session.scalar(
        repo.organization_items(organization_id).where(
            a.OrganizationAcademicItem.id == item_id
        )
    )
    if item is None:
        raise HTTPException(404, "Catalog item unavailable")
    return (
        await session.scalars(
            repo.regulation_versions(item.id).where(
                a.CatalogRegulation.retired_at.is_(None)
            )
        )
    ).all()


@router.get(
    OrganizationPath + "/{item_id}/regulations/analysis",
    response_model=s.PlanningAnalysisOut,
)
async def planning_analysis(
    organization_id: uuid.UUID, item_id: uuid.UUID, session: Session, user: User
):
    return await service.planning_analysis(session, user.id, organization_id, item_id)


@router.post(
    OrganizationPath + "/{item_id}/regulations/{publication_id}/analysis",
    response_model=s.CatalogRegulationOut,
)
async def queue_planning_analysis(
    organization_id: uuid.UUID,
    item_id: uuid.UUID,
    publication_id: uuid.UUID,
    session: Session,
    user: User,
):
    return await service.queue_planning_analysis(
        session, user.id, organization_id, item_id, publication_id
    )


@router.post(
    OrganizationPath + "/{item_id}/regulations/{level_position}",
    response_model=s.CatalogRegulationOut,
    status_code=201,
    openapi_extra=PDF_BODY,
)
async def publish_regulation(
    organization_id: uuid.UUID,
    item_id: uuid.UUID,
    level_position: int,
    request: Request,
    session: Session,
    user: User,
    data: Annotated[s.CatalogRegulationQuery, Query()],
):
    if not 0 <= level_position <= 2147483647:
        raise HTTPException(422, "Invalid level position")
    payload = (
        None
        if data.replaces and data.keep_pdf
        else await regulation_payload(request, session, user.id, organization_id)
    )
    return await service.publish_regulation(
        session,
        user.id,
        organization_id,
        item_id,
        level_position,
        data,
        payload,
        data.replaces,
    )


async def regulation_payload(
    request: Request, session: AsyncSession, actor, organization_id
) -> bytes:
    if request.headers.get("content-type") != "application/pdf":
        raise HTTPException(415, "A PDF file is required")
    await require_organization(
        session,
        actor,
        organization_id,
        service.REGULATION_PERMISSION,
        jurisdiction=None,
    )
    await session.rollback()
    maximum = get_settings().document_max_bytes
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > maximum:
            raise HTTPException(413, "Document size limit exceeded")
        payload.extend(chunk)
    return bytes(payload)


@router.delete(
    OrganizationPath + "/{item_id}/regulations/{publication_id}", status_code=204
)
async def remove_regulation(
    organization_id: uuid.UUID,
    item_id: uuid.UUID,
    publication_id: uuid.UUID,
    session: Session,
    user: User,
):
    await service.remove_regulation(
        session, user.id, organization_id, item_id, publication_id
    )
    return Response(status_code=204)


@router.get(
    OrganizationPath + "/{item_id}/regulations/{publication_id}/source",
    response_model=s.CatalogSourceOut,
)
async def regulation_source(
    organization_id: uuid.UUID,
    item_id: uuid.UUID,
    publication_id: uuid.UUID,
    session: Session,
    user: User,
):
    await service.require_catalog_manager(session, user.id, organization_id)
    publication = await session.scalar(
        repo.regulation_versions(item_id)
        .join(a.OrganizationAcademicItem)
        .where(
            a.OrganizationAcademicItem.organization_id == organization_id,
            a.CatalogRegulation.id == publication_id,
            a.CatalogRegulation.retired_at.is_(None),
        )
    )
    if publication is None:
        raise HTTPException(404, "Regulation unavailable")
    return s.CatalogSourceOut(
        url=await storage.signed_url(
            service.regulation_key(organization_id, publication.id)
        ),
        expires_in=60,
    )


@router.get(
    InstitutionPath + "/adoptions/{program_subject_id}/regulation",
    response_model=s.CatalogRegulationOut | None,
)
async def adoption_regulation(
    institution_id: uuid.UUID,
    program_subject_id: uuid.UUID,
    session: Session,
    user: User,
):
    _, regulation = await service.adopted_regulation(
        session, user.id, institution_id, program_subject_id
    )
    return regulation


@router.get(
    InstitutionPath + "/adoptions/{program_subject_id}/regulation/source",
    response_model=s.CatalogSourceOut,
)
async def adoption_regulation_source(
    institution_id: uuid.UUID,
    program_subject_id: uuid.UUID,
    session: Session,
    user: User,
):
    organization, regulation = await service.adopted_regulation(
        session, user.id, institution_id, program_subject_id
    )
    if regulation is None:
        raise HTTPException(404, "Regulation unavailable")
    return s.CatalogSourceOut(
        url=await storage.signed_url(
            service.regulation_key(organization, regulation.id)
        ),
        expires_in=60,
    )


@router.get(InstitutionPath, response_model=list[s.CatalogItemOut])
async def available(institution_id: uuid.UUID, session: Session, user: User):
    organization = await service.institution_organization(
        session, user.id, institution_id
    )
    return (
        await session.scalars(
            repo.organization_items(organization).order_by(
                a.OrganizationAcademicItem.code
            )
        )
    ).all()


@router.post(InstitutionPath + "/adoptions", response_model=s.ProgramSubjectOut)
async def adopt(
    institution_id: uuid.UUID, data: s.CatalogAdoptionIn, session: Session, user: User
):
    return await service.adopt(session, user.id, institution_id, data)


@router.get(
    InstitutionPath + "/teaching-options", response_model=list[s.CatalogTeachingOption]
)
async def teaching_options(institution_id: uuid.UUID, session: Session, user: User):
    await service.institution_organization(session, user.id, institution_id)
    return await read_teaching_options(session, institution_id)


async def read_teaching_options(session, institution_id):
    rows = (await session.execute(repo.teaching_options(institution_id))).all()
    return [
        s.CatalogTeachingOption(
            id=item,
            program_id=program,
            level_id=level,
            label=" · ".join(part for part in (name, program_name, level_name) if part),
        )
        for item, program, level, name, program_name, level_name in rows
    ]


@router.get(OrganizationInstitutionCatalog, response_model=s.InstitutionCatalogOptions)
async def organization_institution_catalog(
    organization_id: uuid.UUID, institution_id: uuid.UUID, session: Session, user: User
):
    await service.require_organization_adoption(
        session, user.id, organization_id, institution_id
    )
    programs = (
        await session.scalars(
            select(a.Program)
            .where(
                a.Program.institution_id == institution_id,
                a.Program.status != "archived",
            )
            .order_by(a.Program.name)
        )
    ).all()
    levels = (
        await session.scalars(
            select(a.Level)
            .where(a.Level.institution_id == institution_id)
            .order_by(a.Level.position)
        )
    ).all()
    subjects = (
        await session.scalars(
            select(a.Subject)
            .where(
                a.Subject.institution_id == institution_id, a.Subject.status == "active"
            )
            .order_by(a.Subject.name)
        )
    ).all()
    items = (
        await session.scalars(
            repo.organization_items(organization_id).order_by(
                a.OrganizationAcademicItem.code
            )
        )
    ).all()
    return {
        "items": items,
        "programs": programs,
        "levels": levels,
        "subjects": subjects,
        "cycles": await cycle_options(session, organization_id),
        "adopted": await read_teaching_options(session, institution_id),
    }


@router.post(OrganizationInstitutionCatalog, response_model=s.ProgramSubjectOut)
async def organization_adopt_for_institution(
    organization_id: uuid.UUID,
    institution_id: uuid.UUID,
    data: s.CatalogAdoptionIn,
    session: Session,
    user: User,
):
    return await service.adopt(
        session, user.id, institution_id, data, organization=organization_id
    )


@router.get(InstitutionPath + "/teachers", response_model=list[s.CatalogTeacherOption])
async def teachers(institution_id: uuid.UUID, session: Session, user: User):
    await service.institution_organization(session, user.id, institution_id)
    rows = (await session.execute(repo.teacher_options(institution_id))).all()
    return [
        s.CatalogTeacherOption(id=item, label=name or email or str(item))
        for item, name, email in rows
    ]


@router.post(InstitutionPath + "/classrooms", response_model=s.CatalogClassroomOut)
async def provision(
    institution_id: uuid.UUID, data: s.CatalogClassroomIn, session: Session, user: User
):
    return await service.assign_classroom(session, user.id, institution_id, data)


@router.post(
    InstitutionPath + "/section-assignments", response_model=list[s.CatalogClassroomOut]
)
async def assign_section(
    institution_id: uuid.UUID,
    data: s.SectionAssignmentsIn,
    session: Session,
    user: User,
):
    return await service.assign_section(session, user.id, institution_id, data)


@router.get(
    InstitutionPath + "/classrooms/{group_id}/reference",
    response_model=s.ClassroomReferenceOut,
)
async def reference(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    item, regulation = await service.classroom_catalog_details(
        session, user.id, institution_id, group_id
    )
    catalog_item = s.CatalogItemOut.model_validate(item) if item else None
    if regulation:
        return s.ClassroomReferenceOut(
            provisioned=True,
            reference=None,
            regulation=s.CatalogRegulationOut.model_validate(regulation),
            catalog_item=catalog_item,
        )
    snapshot, row = await service.classroom_reference(
        session, user.id, institution_id, group_id
    )
    source = None
    if row:
        version, title = row
        source = s.CatalogReferenceOut(
            version_id=version.id, title=title, number=version.number
        )
    return s.ClassroomReferenceOut(
        provisioned=snapshot is not None, reference=source, catalog_item=catalog_item
    )


@router.get(
    InstitutionPath + "/classrooms/{group_id}/reference/source",
    response_model=s.CatalogSourceOut,
)
async def source(
    institution_id: uuid.UUID, group_id: uuid.UUID, session: Session, user: User
):
    organization, regulation = await service.classroom_regulation(
        session, user.id, institution_id, group_id
    )
    if regulation:
        return s.CatalogSourceOut(
            url=await storage.signed_url(
                service.regulation_key(organization, regulation.id)
            ),
            expires_in=60,
        )
    _, row = await service.classroom_reference(
        session, user.id, institution_id, group_id
    )
    if row is None:
        raise HTTPException(404, "Classroom source unavailable")
    return s.CatalogSourceOut(
        url=await storage.signed_url(row[0].object_key), expires_in=60
    )
