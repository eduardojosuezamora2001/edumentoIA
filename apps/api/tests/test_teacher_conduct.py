import asyncio
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.classroom import policies
from app.identity_access.models import now_utc
from app.students import conduct
from app.students.schemas import ConductReportIn


def test_teacher_cannot_report_student_outside_assigned_classroom(monkeypatch):
    actor, institution, student, group = [uuid.uuid4() for _ in range(4)]
    access = AsyncMock(return_value=True)
    monkeypatch.setattr(policies, "group_access", access)
    monkeypatch.setattr(conduct.repository, "record", AsyncMock(return_value=object()))
    session = MagicMock()
    session.scalar = AsyncMock(return_value=None)
    data = ConductReportIn(
        occurred_at=now_utc(), category="minor", description="Descripción del incidente",
    )

    with pytest.raises(HTTPException) as denied:
        asyncio.run(conduct.create_report(session, actor, institution, student, data, group_id=group))

    assert denied.value.status_code == 404
    access.assert_awaited_once_with(session, actor, institution, group, write=True)
    session.add.assert_not_called()
