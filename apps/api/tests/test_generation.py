import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.classroom.generation_worker import validate_results
from app.classroom.schemas import GenerationIn


@pytest.mark.parametrize("kind", ["single", "multiple", "matching", "short", "essay"])
def test_generated_types_are_validated_and_never_autoapproved(kind):
    subject = uuid.uuid4()
    chunk = SimpleNamespace(
        id=uuid.uuid4(),
        version_id=uuid.uuid4(),
        page=2,
        section="Networks",
        text="The curriculum covers safe networks.",
    )
    data = GenerationIn(
        request_id=uuid.uuid4(),
        version_ids=[chunk.version_id],
        topic="Safe networks",
        kind=kind,
        count=1,
    )
    raw = {
        "questions": [
            {
                "content": {
                    "kind": kind,
                    "prompt": "Explain safe networks",
                    "difficulty": "medium",
                    "state": "approved",
                    "subject_id": str(uuid.uuid4()),
                    "points": "1",
                    "options": [
                        {"id": "a", "text": "Safe"},
                        {"id": "b", "text": "Unsafe"},
                    ],
                    "expected": ["a"],
                    "pairs": {"Network": "Safe design"} if kind == "matching" else {},
                    "feedback": "Teacher-reviewed answer needed",
                },
                "citations": [{"chunk_id": str(chunk.id), "quote": chunk.text}],
            }
        ]
    }
    result = validate_results(raw, data, [chunk], subject)
    assert result[0]["content"]["state"] == "draft"
    assert result[0]["content"]["subject_id"] == str(subject)
    assert result[0]["sources"][0]["page"] == 2
    raw["questions"][0]["citations"][0]["quote"] = "An invented official regulation"
    with pytest.raises(HTTPException):
        validate_results(raw, data, [chunk], subject)


def test_generation_abstains_and_rejects_invalid_count():
    data = GenerationIn(
        request_id=uuid.uuid4(),
        version_ids=[uuid.uuid4()],
        topic="Networks",
        kind="single",
        count=1,
    )
    with pytest.raises(ValueError, match="insufficient_evidence"):
        validate_results({"questions": []}, data, [], uuid.uuid4())
    with pytest.raises(TypeError):
        validate_results({"questions": "untrusted output"}, data, [], uuid.uuid4())
