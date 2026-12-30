import asyncio
import base64
import hashlib
import uuid

import pytest
from fastapi import HTTPException

from app.academic.planning_index import fragment_rows
from app.academic.planning_scope import accepted_scopes, classify_pages, page_samples
from app.academic.planning_summary import summarize_grade
from app.classroom import planning_evidence, schemas
from app.classroom.generation_worker import validate_document, validate_results
from app.classroom.planning_generation import decode_pdf


def test_generation_attachment_requires_pdf_signature():
    pdf = b"%PDF-1.4\n%%EOF"
    assert decode_pdf(base64.b64encode(pdf).decode()) == pdf
    with pytest.raises(HTTPException) as error:
        decode_pdf(base64.b64encode(b"other file").decode())
    assert error.value.status_code == 415


def test_grade_summary_preserves_topics_from_every_batch():
    calls = []

    async def generate(grade, evidence):
        calls.append((grade, evidence))
        return ["Shared topic", str(len(calls))]

    texts = [letter * 13000 for letter in ("a", "b", "c", "d")]
    result = asyncio.run(summarize_grade(1, texts, generate))
    assert calls == [(1, [text]) for text in texts]
    assert result == ["Shared topic", "1", "2", "3", "4"]


def test_classifier_splits_batches_when_the_provider_repeatedly_returns_invalid_json(
    monkeypatch,
):
    import json

    sizes = []
    heading = "UNIDAD DE TERCER AÑO"

    async def no_wait(*_args):
        pass

    class Provider:
        async def generate(self, _system, request):
            pages = json.loads(request)["pages"]
            sizes.append(len(pages))
            if len(pages) > 1:
                raise HTTPException(502, "Invalid JSON from AI provider")
            page = pages[0]["page"]
            return {
                "pages": [
                    {
                        "page": page,
                        "grades": [3],
                        "evidence_page": page,
                        "quote": heading,
                    }
                ]
            }, {}

    monkeypatch.setattr("app.academic.planning_scope.asyncio.sleep", no_wait)
    result = asyncio.run(
        classify_pages(
            [{"page": 124, "text": heading}, {"page": 125, "text": heading}],
            "Español",
            Provider(),
            no_wait,
        )
    )
    assert sizes == [2, 2, 1, 1]
    assert {page: scope.grades for page, scope in result.items()} == {
        124: (3,),
        125: (3,),
    }


def test_planning_scopes_preserve_shared_grades_and_reject_other_grades():
    shared = "UNIDAD DE COMPRENSIÓN Y EXPRESIÓN ORAL PARA LOS DOS PRIMEROS AÑOS"
    third = "UNIDAD DE TERCER AÑO"
    batch = page_samples(
        [
            {"page": 59, "text": shared},
            {"page": 60, "text": "Escuchar textos narrativos."},
            {"page": 180, "text": third},
            {"page": 181, "text": "Lectura de textos informativos."},
        ]
    )
    scopes = accepted_scopes(
        {
            "pages": [
                {"page": 60, "grades": [1, 2], "evidence_page": 59, "quote": shared},
                {"page": 180, "grades": [3], "evidence_page": 180, "quote": third},
                {"page": 181, "grades": [1], "evidence_page": 180, "quote": third},
            ]
        },
        batch,
        {1, 2, 3},
    )
    rows = fragment_rows(
        uuid.uuid4(),
        [{"page": page, "section": "", "text": "Lectura"} for page in (60, 180, 181)],
        scopes,
        (1, 2, 3),
    )
    assert [row["grades"] for row in rows] == [[1, 2], [3]]
    assert rows[0]["scope_page"] == 59


def test_scope_evidence_must_be_literal_and_within_the_page_or_its_unit():
    batch = page_samples([{"page": 180, "text": "UNIDAD DE TERCER AÑO"}])
    assert not accepted_scopes(
        {
            "pages": [
                {
                    "page": 180,
                    "grades": [3],
                    "evidence_page": 180,
                    "quote": "Una frase inventada.",
                },
            ]
        },
        batch,
        {1, 2, 3},
    )


def test_pdf_retrieval_prioritizes_topic_and_keeps_page_number(monkeypatch):
    payload = b"PDF with selectable text"

    async def download(key):
        assert key == "private-planning"
        return payload

    def extract_file(data, *, timeout, allow_ocr):
        assert data == payload and timeout == 45 and not allow_ocr
        return [
            {"page": 1, "text": "La planificación organiza las actividades."},
            {"page": 2, "text": "La acentuación ayuda a identificar la sílaba tónica."},
        ]

    monkeypatch.setattr(planning_evidence.storage, "download", download)
    monkeypatch.setattr(planning_evidence, "extract_file", extract_file)
    descriptor = planning_evidence.InputSource(
        "private-planning",
        uuid.uuid4(),
        "Español",
        2,
        hashlib.sha256(payload).hexdigest(),
        "planning",
    )
    chunks = asyncio.run(
        planning_evidence.extract(descriptor, planning_evidence.terms("acentuacion"), 1)
    )
    assert len(chunks) == 1
    assert chunks[0].page == 2
    assert chunks[0].source_kind == "planning"


def test_each_generated_question_requires_a_verified_planning_quote():
    plan = planning_evidence.Evidence(
        uuid.uuid4(),
        uuid.uuid4(),
        1,
        "",
        "Identificar la idea principal.",
        "Español",
        1,
        "planning",
    )
    supplement = planning_evidence.Evidence(
        uuid.uuid4(),
        uuid.uuid4(),
        1,
        "",
        "La lectura trata de un jardín.",
        "Lectura.pdf",
        None,
        "supplement",
    )
    data = schemas.PlanningGenerationRequest(
        request_id=uuid.uuid4(),
        planning_id=plan.version_id,
        topic="Comprensión lectora",
        kind="single",
        count=1,
        files=[],
    )
    item = {
        "content": {
            "kind": "single",
            "prompt": "¿Cuál es la idea principal de la lectura?",
            "options": [
                {"id": "a", "text": "Un jardín"},
                {"id": "b", "text": "Un museo"},
            ],
            "expected": ["a"],
            "points": 1,
        },
        "citations": [{"chunk_id": str(supplement.id), "quote": supplement.text}],
    }
    with pytest.raises(ValueError, match="insufficient_evidence"):
        validate_results({"questions": [item]}, data, [plan, supplement], uuid.uuid4())
    item["citations"].append({"chunk_id": str(plan.id), "quote": plan.text})
    result = validate_results(
        {"questions": [item]}, data, [plan, supplement], uuid.uuid4()
    )
    assert [source["source_kind"] for source in result[0]["sources"]] == [
        "supplement",
        "planning",
    ]
    assert result[0]["content"]["state"] == "draft"


def test_project_document_keeps_verified_sources_without_requiring_exam_guideline():
    plan = planning_evidence.Evidence(
        uuid.uuid4(),
        uuid.uuid4(),
        2,
        "",
        "Identificar la idea principal.",
        "Planeamiento",
        1,
        "planning",
    )
    data = schemas.PlanningGenerationIn(
        request_id=uuid.uuid4(),
        planning_id=plan.version_id,
        topic="Comprensión lectora",
        activity_kind="project",
        output_format="document",
    )
    raw = {
        "document": {
            "title": "Proyecto de lectura",
            "body": "Entregá una síntesis con la idea principal.",
        },
        "citations": [{"chunk_id": str(plan.id), "quote": plan.text}],
    }
    assert not data.uses_exam_guideline
    assert data.kind is None
    [draft] = validate_document(raw, [plan], data.uses_exam_guideline)
    assert draft["document"] == raw["document"]
    assert draft["sources"][0]["source_kind"] == "planning"
    original = {**raw, "citations": []}
    [draft] = validate_document(original, [], False, contextual=True)
    assert draft["sources"] == []
    with pytest.raises(ValueError, match="insufficient_evidence"):
        validate_document(raw, [plan], require_guideline=True, contextual=True)
