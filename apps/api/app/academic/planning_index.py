"""Process a published planning version once and reuse its scoped fragments."""

import asyncio
import hashlib
import logging
import uuid
from datetime import timedelta

from sqlalchemy import insert, select, update

from app.academic.catalog_policy import item_grades
from app.academic.catalog_service import regulation_key
from app.academic.models import (
    CatalogPlanningFragment,
    CatalogRegulation,
    OrganizationAcademicItem,
)
from app.academic.planning_scope import PageScope, classify_pages, terms
from app.documents_rag import storage
from app.documents_rag.pdf import chunk_pages
from app.documents_rag.providers import get_provider
from app.documents_rag.worker import extract_file
from app.identity_access.models import now_utc
from app.tenancy.models import GoverningOrganization

logger = logging.getLogger(__name__)
LEASE = timedelta(minutes=5)
MAX_ATTEMPTS = 3


class LeaseLost(Exception):
    pass


async def claim(factory):
    regulation = CatalogRegulation
    now = now_utc()
    eligible = (
        regulation.retired_at.is_(None),
        regulation.index_status.in_(("queued", "running")),
        regulation.index_available_at <= now,
    )
    async with factory.begin() as session:
        await session.execute(
            update(regulation)
            .where(*eligible, regulation.index_attempts >= MAX_ATTEMPTS)
            .values(index_status="failed", index_token=None)
        )
        item = await session.scalar(
            select(regulation)
            .where(*eligible, regulation.index_attempts < MAX_ATTEMPTS)
            .order_by(regulation.index_available_at, regulation.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if item is None:
            return None
        item.index_status = "running"
        item.index_attempts += 1
        item.index_token = uuid.uuid4()
        item.index_available_at = now + LEASE
        return item.id, item.index_token


async def locked_version(session, version_id, token):
    version = await session.get(CatalogRegulation, version_id, with_for_update=True)
    if (
        version is None
        or version.index_status != "running"
        or version.index_token != token
        or version.retired_at is not None
    ):
        raise LeaseLost
    return version


def fragment_rows(version_id, chunks, scopes, publication_grades):
    rows = []
    for index, chunk in enumerate(chunks):
        scope = scopes.get(chunk["page"], PageScope((), None, None))
        grades = sorted(set(scope.grades).intersection(publication_grades))
        if not grades:
            continue
        rows.append(
            {
                "id": uuid.uuid5(version_id, str(index)),
                "regulation_id": version_id,
                **chunk,
                "grades": grades,
                "scope_page": scope.evidence_page,
                "scope_quote": scope.quote,
                "keywords": sorted(terms(chunk["section"] + " " + chunk["text"])),
            }
        )
    return rows


async def run_job(factory, claimed, provider=None):
    version_id, token = claimed
    stage = "publication"

    async def renew():
        async with factory.begin() as session:
            version = await locked_version(session, version_id, token)
            version.index_available_at = now_utc() + LEASE

    try:
        async with factory.begin() as session:
            version = await locked_version(session, version_id, token)
            item, organization_type = (
                await session.execute(
                    select(
                        OrganizationAcademicItem,
                        GoverningOrganization.organization_type,
                    )
                    .join(
                        GoverningOrganization,
                        GoverningOrganization.id
                        == OrganizationAcademicItem.organization_id,
                    )
                    .where(OrganizationAcademicItem.id == version.item_id)
                )
            ).one()
            key = regulation_key(item.organization_id, version_id)
            checksum = version.checksum
            name = item.name
            scope_grades = item_grades(
                organization_type, item.cycle_code, item.grade_position
            )
            explicit_grade = version.level_position

        stage = "download"
        payload = await storage.download(key)
        if hashlib.sha256(payload).hexdigest() != checksum:
            raise ValueError("planning_checksum_mismatch")
        stage = "extraction"
        pages = await asyncio.to_thread(extract_file, payload, allow_ocr=False)
        stage = "classification"
        if organization_type == "MEP":
            publication_grades = (
                (explicit_grade,)
                if explicit_grade
                else scope_grades or tuple(range(1, 13))
            )
            scopes = await classify_pages(
                pages,
                name,
                provider or get_provider(structured_classification=True),
                renew,
                publication_grades,
            )
        else:
            # Preserve the declared publication scope for other organizations.
            publication_grades = (explicit_grade,)
            scopes = {
                page["page"]: PageScope(publication_grades, None, None)
                for page in pages
            }
        scoped_pages = [
            page
            for page in pages
            if page["page"] in scopes
            and set(scopes[page["page"]].grades).intersection(publication_grades)
        ]
        rows = (
            fragment_rows(
                version_id, chunk_pages(scoped_pages), scopes, publication_grades
            )
            if scoped_pages
            else []
        )

        stage = "save_fragments"
        async with factory.begin() as session:
            version = await locked_version(session, version_id, token)
            if rows:
                await session.execute(insert(CatalogPlanningFragment), rows)
            version.index_status = "ready" if rows else "needs_review"
            version.index_attempts = 0
            version.index_available_at = now_utc()
            version.grade_summaries = None
            version.index_token = None
    except LeaseLost:
        return
    except Exception as error:  # noqa: BLE001 - worker boundary records sanitized failures
        logger.warning(
            "Planning index %s failed at %s (%s, HTTP %s, SQLSTATE %s)",
            version_id,
            stage,
            type(error).__name__,
            getattr(error, "status_code", None),
            getattr(getattr(error, "orig", None), "sqlstate", None),
        )
        async with factory.begin() as session:
            try:
                version = await locked_version(session, version_id, token)
            except LeaseLost:
                return
            version.index_status = (
                "failed" if version.index_attempts >= MAX_ATTEMPTS else "queued"
            )
            version.index_available_at = now_utc() + timedelta(
                seconds=30 * 2**version.index_attempts
            )
            version.index_token = None


async def serve(factory):
    while True:
        claimed = await claim(factory)
        if claimed:
            await run_job(factory, claimed)
        else:
            await asyncio.sleep(3)
