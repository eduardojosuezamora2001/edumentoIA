import uuid
from datetime import date

import pytest
from pydantic import ValidationError

from app.academic.schedule import BlockIn, TargetOut, TemplateIn, conflicts


def test_conflicts_cover_teacher_and_section_and_allow_adjacent_slots():
    section = uuid.uuid4()
    teacher = uuid.uuid4()
    base = TargetOut(
        id=uuid.uuid4(),
        group_id=uuid.uuid4(),
        subject="Spanish",
        code="6-A",
        teacher=None,
        membership_id=teacher,
        starts_on=date(2026, 1, 1),
        ends_on=date(2026, 12, 1),
        section_ids=[section],
    )
    preferred = BlockIn(
        assignment_id=base.id, weekday=0, start_minute=420, end_minute=465
    )
    overlapping = preferred.model_copy(update={"start_minute": 450, "end_minute": 480})
    independent = base.model_copy(update={"group_id": uuid.uuid4(), "section_ids": []})
    same_section = base.model_copy(
        update={"group_id": uuid.uuid4(), "membership_id": uuid.uuid4()}
    )
    assert conflicts(preferred, overlapping, base, independent)
    assert conflicts(preferred, overlapping, base, same_section)
    assert not conflicts(
        preferred,
        overlapping,
        base,
        independent.model_copy(update={"membership_id": uuid.uuid4()}),
    )
    assert not conflicts(
        preferred,
        overlapping.model_copy(update={"start_minute": 465}),
        base,
        same_section,
    )
    with pytest.raises(ValidationError):
        BlockIn(assignment_id=base.id, weekday=0, start_minute=465, end_minute=420)


def test_template_sorts_rows_and_rejects_overlapping_breaks():
    lesson = {
        "id": uuid.uuid4(),
        "kind": "class",
        "start_minute": 480,
        "end_minute": 525,
    }
    recess = {
        "id": uuid.uuid4(),
        "kind": "break",
        "start_minute": 525,
        "end_minute": 540,
    }
    template = TemplateIn.model_validate({"rows": [recess, lesson]})
    assert [row.kind for row in template.rows] == ["class", "break"]
    with pytest.raises(ValidationError):
        TemplateIn.model_validate({"rows": [lesson, {**recess, "start_minute": 510}]})
