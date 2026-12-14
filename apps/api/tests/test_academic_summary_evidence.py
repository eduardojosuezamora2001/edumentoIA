import pytest

from app.students.academic_summary import validate_summary_evidence
from app.students.schemas import AcademicSummaryResult


def test_year_feedback_and_career_ideas_are_grounded_in_history():
    metrics = [
        {"year": 2024, "subjects": [{"subject": "Matemáticas", "scored_activities": 3}]},
        {"year": 2025, "subjects": []},
    ]
    result = AcademicSummaryResult.model_validate({
        "overview": "El historial disponible cubre dos años.",
        "evidence_years": [2024, 2025],
        "year_feedback": [
            {"year": 2024, "feedback": "Hay notas de Matemáticas."},
            {"year": 2025, "feedback": "No hay notas para comparar."},
        ],
        "suggestions": [],
        "career_ideas": [{
            "area": "Matemáticas",
            "reason": "Podés explorar estudios que usen razonamiento cuantitativo.",
            "evidence": [{"year": 2024, "subject": "Matemáticas"}],
        }],
    })
    validate_summary_evidence(result, metrics)
    result.career_ideas[0].evidence[0].subject = "Informática"
    with pytest.raises(ValueError, match="unsupported evidence"):
        validate_summary_evidence(result, metrics)
