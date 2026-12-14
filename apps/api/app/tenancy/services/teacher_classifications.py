import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator
from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


class TeacherClassification(BaseModel):
    category: Label
    specialty: Label


class TeacherClassificationsIn(BaseModel):
    items: list[TeacherClassification] = Field(max_length=30)

    @field_validator("items")
    @classmethod
    def unique_items(
        cls, items: list[TeacherClassification]
    ) -> list[TeacherClassification]:
        keys = {(item.category.casefold(), item.specialty.casefold()) for item in items}
        if len(keys) != len(items):
            raise ValueError("Duplicate category and specialty")
        return items


class TeacherAreasIn(BaseModel):
    items: list[Label] = Field(max_length=30)

    @field_validator("items")
    @classmethod
    def unique_areas(cls, items: list[str]) -> list[str]:
        keys = [item.casefold() for item in items]
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate teacher area")
        return items


class TeacherClassificationRecord(Base):
    __tablename__ = "mep_teacher_classifications"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("governing_organizations.id"), primary_key=True
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id"), primary_key=True
    )
    items: Mapped[list[dict[str, str]]] = mapped_column(JSONB, nullable=False)
    areas: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
