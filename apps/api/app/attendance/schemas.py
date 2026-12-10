import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AttendanceStatus = Literal["present", "absent", "late"]


class ClassSessionIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    occurs_on: date | None = None
    label: str = Field(default="", max_length=100)


class ClassSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    group_id: uuid.UUID
    occurs_on: date
    label: str
    created_at: datetime


class AttendanceIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    enrollment_id: uuid.UUID
    status: AttendanceStatus
    observation: str = Field(default="", max_length=500)


class AttendanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    session_id: uuid.UUID
    enrollment_id: uuid.UUID
    status: AttendanceStatus
    observation: str
    recorded_at: datetime


class AttendanceCorrectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: AttendanceStatus
    observation: str = Field(default="", max_length=500)
    reason: str = Field(min_length=3, max_length=500)


class AttendanceRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    old_status: AttendanceStatus
    new_status: AttendanceStatus
    old_observation: str
    new_observation: str
    reason: str
    changed_by: uuid.UUID
    changed_at: datetime


class JustificationIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=3, max_length=1000)


class JustificationDecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: Literal["accepted", "rejected"]
    reason: str = Field(min_length=3, max_length=500)


class JustificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    entry_id: uuid.UUID
    reason: str
    status: Literal["submitted", "accepted", "rejected"]
    submitted_at: datetime
    decided_at: datetime | None
    decision_reason: str | None


class AttendanceSummaryOut(BaseModel):
    group_id: uuid.UUID
    sessions: int
    present: int
    absent: int
    late: int
    justified: int


class RosterEntryOut(BaseModel):
    enrollment_id: uuid.UUID
    record_id: uuid.UUID
    display_name: str
