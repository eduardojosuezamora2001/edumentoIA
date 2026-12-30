"""Bounded retrieval from the published plan and per-request PDFs."""

import asyncio
import hashlib
import subprocess
import uuid
from dataclasses import dataclass

from sqlalchemy import select

from app.academic.models import CatalogPlanningFragment
from app.academic.planning_scope import terms
from app.classroom.planning_generation import file_key
from app.documents_rag import storage
from app.documents_rag.pdf import chunk_pages
from app.documents_rag.worker import extract_file


@dataclass(frozen=True)
class InputSource:
    key: str
    version_id: uuid.UUID
    title: str
    number: int | None
    checksum: str
    kind: str


@dataclass(frozen=True)
class Evidence:
    id: uuid.UUID
    version_id: uuid.UUID
    page: int
    section: str
    text: str
    document_title: str
    version_number: int | None
    source_kind: str


async def extract(source: InputSource, topic: set[str], limit: int) -> list[Evidence]:
    payload = await storage.download(source.key)
    if hashlib.sha256(payload).hexdigest() != source.checksum:
        raise ValueError("generation_pdf_unreadable")
    try:
        pages = await asyncio.to_thread(
            extract_file, payload, timeout=45, allow_ocr=False
        )
        chunks = chunk_pages(pages)
    except (ValueError, subprocess.TimeoutExpired) as exc:
        raise ValueError("generation_pdf_unreadable") from exc
    chunks.sort(
        key=lambda item: len(topic & terms(item["section"] + " " + item["text"])),
        reverse=True,
    )
    return [
        Evidence(
            uuid.uuid5(
                source.version_id,
                f"{item['page']}:{index}:{hashlib.sha256(item['text'].encode()).hexdigest()}",
            ),
            source.version_id,
            item["page"],
            item["section"],
            item["text"],
            source.title,
            source.number,
            source.kind,
        )
        for index, item in enumerate(chunks[:limit])
    ]


async def retrieve_planning(
    session, regulation, grade: int | None, topic: str
) -> list[Evidence]:
    if regulation.index_status != "ready":
        raise ValueError("planning_index_unavailable")
    if grade is None:
        return []
    query = select(CatalogPlanningFragment).where(
        CatalogPlanningFragment.regulation_id == regulation.id,
        CatalogPlanningFragment.grades.overlap([grade]),
    )
    keywords = terms(topic)
    if keywords:
        query = query.where(CatalogPlanningFragment.keywords.overlap(sorted(keywords)))
    rows = (await session.scalars(query)).all()
    if not rows and keywords & {"sonido", "sonidos", "silaba", "silabas", "rima", "rimas"}:
        # Keep the confirmed grade filter when matching classroom vocabulary
        # to the terminology used by the curriculum.
        keywords |= {"fonema", "fonemas", "fonologica", "silaba", "silabas"}
        rows = (
            await session.scalars(
                select(CatalogPlanningFragment).where(
                    CatalogPlanningFragment.regulation_id == regulation.id,
                    CatalogPlanningFragment.grades.overlap([grade]),
                    CatalogPlanningFragment.keywords.overlap(sorted(keywords)),
                )
            )
        ).all()
    ranked = sorted(
        rows,
        key=lambda row: (-len(keywords.intersection(row.keywords)), row.page, row.id),
    )
    return [
        Evidence(
            row.id,
            regulation.id,
            row.page,
            row.section,
            row.text,
            regulation.title,
            regulation.number,
            "planning",
        )
        for row in ranked[:5]
    ]


async def load_supplements(institution, job_id, data, guideline=None) -> list[Evidence]:
    extras = [
        InputSource(
            file_key(institution, job_id, index),
            uuid.uuid5(job_id, str(index)),
            item.name,
            None,
            item.checksum,
            "supplement",
        )
        for index, item in enumerate(data.files)
    ]
    topic = terms(data.topic)
    guideline_source = (
        InputSource(
            guideline.object_key,
            guideline.id,
            guideline.title,
            guideline.number,
            guideline.checksum,
            "guideline",
        )
        if guideline
        else None
    )
    tasks = [extract(source, topic, 3) for source in extras]
    if guideline_source:
        guideline_terms = terms(
            "prueba escrita lineamientos tecnicos elaboracion evaluacion instrucciones tabla especificaciones seleccion respuesta construida"
        )
        tasks.append(extract(guideline_source, topic | guideline_terms, 6))
    batches = await asyncio.gather(*tasks)
    return [chunk for batch in batches for chunk in batch]
