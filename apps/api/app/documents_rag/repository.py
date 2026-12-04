import uuid
from dataclasses import dataclass

from sqlalchemy import or_, select

from app.documents_rag import models as m


@dataclass(frozen=True)
class RetrievedChunk:
    id: uuid.UUID
    version_id: uuid.UUID
    page: int
    section: str
    text: str
    document_id: uuid.UUID
    document_title: str
    version_number: int


def readable_versions(institution: uuid.UUID, actor: uuid.UUID):
    adopted = select(m.Adoption.version_id).where(
        m.Adoption.institution_id == institution
    )
    return (
        select(m.Version.id)
        .join(m.Document, m.Document.id == m.Version.document_id)
        .where(
            m.Version.status == "published",
            or_(
                (m.Document.institution_id == institution)
                & ((m.Document.scope != "personal") | (m.Document.owner_id == actor)),
                (m.Document.scope == "official") & m.Version.id.in_(adopted),
            ),
        )
    )


async def retrieve(
    session,
    institution,
    actor,
    versions,
    vector,
    model,
    threshold,
    *,
    eligible_chunks=None,
):
    # The authorization predicate is part of the SQL before ranking and LIMIT.
    distance = m.Chunk.embedding.cosine_distance(vector)
    query = (
        select(
            m.Chunk,
            m.Document.id,
            m.Document.title,
            m.Version.number,
            distance.label("distance"),
        )
        .join(m.Version, m.Version.id == m.Chunk.version_id)
        .join(m.Document, m.Document.id == m.Version.document_id)
        .where(
            m.Chunk.version_id.in_(readable_versions(institution, actor)),
            m.Chunk.version_id.in_(versions),
            m.Chunk.model == model,
            distance <= threshold,
        )
        .order_by(distance, m.Chunk.id)
        .limit(8)
    )
    if eligible_chunks is not None:
        query = query.where(m.Chunk.id.in_(eligible_chunks))
    return [
        RetrievedChunk(
            row[0].id,
            row[0].version_id,
            row[0].page,
            row[0].section,
            row[0].text,
            row[1],
            row[2],
            row[3],
        )
        for row in (await session.execute(query)).all()
    ]
