import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class AttendanceTotals(BaseModel):
    present: int = 0
    absent: int = 0
    late: int = 0
    justified: int = 0


class EnrollmentHistory(BaseModel):
    enrollment_id: uuid.UUID
    group_id: uuid.UUID
    group_code: str
    program_name: str
    level_name: str | None
    subject_name: str
    period_name: str
    status: str
    started_at: datetime
    ended_at: datetime | None
    attendance: AttendanceTotals
    published_grades: int
    result_percent: Decimal | None


class StudentHistory(BaseModel):
    record_id: uuid.UUID
    display_name: str
    status: str
    enrollments: list[EnrollmentHistory]


class GroupReport(BaseModel):
    group_id: uuid.UUID
    period_id: uuid.UUID
    active_enrollments: int
    attendance: AttendanceTotals
    grade_items: int
    published_grades: int
    complete_enrollments: int
    closed: bool


class PeriodReport(BaseModel):
    period_id: uuid.UUID
    status: str
    unique_students: int
    as_of: datetime
    groups: list[GroupReport]
