import asyncio
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.classroom import policies
from app.students import conduct, repository


@pytest.mark.parametrize(
    "year, points, expected", [(2026, [10, 20], 70), (2027, [], 100)]
)
def test_student_conduct_uses_enrollment_year(monkeypatch, year, points, expected):
    institution, group, actor, record = (uuid4() for _ in range(4))
    monkeypatch.setattr(policies, "group_access", AsyncMock(return_value=False))
    monkeypatch.setattr(
        repository,
        "student_conduct_scope",
        AsyncMock(return_value=(record, date(year, 2, 1))),
    )
    occurred_at = datetime(year, 3, 1, tzinfo=UTC)
    reports = AsyncMock(
        return_value=[
            SimpleNamespace(
                id=uuid4(),
                category="minor" if deduction == 10 else "serious",
                occurred_at=occurred_at,
                created_at=occurred_at,
                reference_points=deduction,
                description="Recorded incident",
                proposed_action=None,
            )
            for deduction in points
        ]
    )
    monkeypatch.setattr(repository, "conduct_reports", reports)
    session = AsyncMock()
    result = asyncio.run(
        conduct.student_year_conduct(session, actor, institution, group)
    )
    assert (result.year, result.score, len(result.reports)) == (
        year,
        expected,
        len(points),
    )
    assert reports.await_args.args == (session, institution, record, None, 0)
    assert reports.await_args.kwargs["occurred_between"] == (
        datetime(year, 1, 1, 6, tzinfo=UTC),
        datetime(year + 1, 1, 1, 6, tzinfo=UTC),
    )


def test_student_conduct_does_not_allow_teacher_access(monkeypatch):
    monkeypatch.setattr(policies, "group_access", AsyncMock(return_value=True))
    scope = AsyncMock()
    monkeypatch.setattr(repository, "student_conduct_scope", scope)
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            conduct.student_year_conduct(AsyncMock(), uuid4(), uuid4(), uuid4())
        )
    assert error.value.status_code == 403
    scope.assert_not_awaited()
