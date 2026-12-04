import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SchemeIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    offering_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)


class SchemeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    offering_id: uuid.UUID
    name: str
    status: Literal["draft", "active"]


class CategoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=120)
    weight: Decimal = Field(gt=0, le=100, decimal_places=2)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    scheme_id: uuid.UUID
    name: str
    weight: Decimal


class GradebookConfigOut(BaseModel):
    scheme: SchemeOut | None
    categories: list[CategoryOut]


class ItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    activity_id: uuid.UUID
    category_id: uuid.UUID


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    group_id: uuid.UUID
    activity_id: uuid.UUID
    category_id: uuid.UUID
    max_points: Decimal


class GradeIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    enrollment_id: uuid.UUID
    points: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    attempt_id: uuid.UUID | None = None
    comment: str = Field(default="", max_length=1000)
    reason: str | None = Field(default=None, min_length=3, max_length=500)

    @model_validator(mode="after")
    def exactly_one_source(self):
        if (self.points is None) == (self.attempt_id is None):
            raise ValueError("Provide either manual points or an assessment attempt")
        return self


class GradeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    item_id: uuid.UUID
    enrollment_id: uuid.UUID
    points: Decimal
    status: Literal["draft", "published"]
    source: Literal["manual", "assessment"]
    source_attempt_id: uuid.UUID | None
    comment: str


class GradeRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    old_points: Decimal
    new_points: Decimal
    old_status: str
    new_status: str
    reason: str
    changed_by: uuid.UUID
    changed_at: datetime


class ClosureOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    group_id: uuid.UUID
    closed_by: uuid.UUID
    closed_at: datetime


class PeriodClosureOut(BaseModel):
    period_id: uuid.UUID
    status: Literal["closed"]


class RectificationIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    proposed_points: Decimal = Field(ge=0, decimal_places=2)
    reason: str = Field(min_length=3, max_length=500)


class RectificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    entry_id: uuid.UUID
    proposed_points: Decimal
    reason: str
    status: Literal["requested", "approved", "rejected", "executed"]
    requested_by: uuid.UUID
    reviewed_by: uuid.UUID | None
    executed_by: uuid.UUID | None


class GradeResultOut(BaseModel):
    enrollment_id: uuid.UUID
    result_percent: Decimal | None
    complete: bool
    closed: bool
