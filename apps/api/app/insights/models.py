import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base
from app.identity_access.models import now_utc


class MonitoringEvent(Base):
    __tablename__ = "exam_monitoring_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["attempt_id", "institution_id"],
            ["assessment_attempts.id", "assessment_attempts.institution_id"],
        ),
        UniqueConstraint("id", "institution_id"),
        UniqueConstraint("attempt_id", "client_event_id"),
        CheckConstraint("source IN ('browser','server')"),
        CheckConstraint(
            "kind IN ('heartbeat','online','offline','visible','hidden',"
            "'focus','blur','fullscreen_enter','fullscreen_exit',"
            "'technical_error','autosave_failed')"
        ),
        Index("ix_exam_events_attempt_time", "attempt_id", "observed_at"),
        Index("ix_exam_events_institution_time", "institution_id", "observed_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    attempt_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    kind: Mapped[str] = mapped_column(String(30))
    source: Mapped[str] = mapped_column(String(20), default="browser")
    client_event_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class IncidentReview(Base):
    __tablename__ = "exam_incident_reviews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["attempt_id", "institution_id"],
            ["assessment_attempts.id", "assessment_attempts.institution_id"],
        ),
        ForeignKeyConstraint(
            ["event_id", "institution_id"],
            ["exam_monitoring_events.id", "exam_monitoring_events.institution_id"],
        ),
        CheckConstraint(
            "classification IN ('technical','explained','inconclusive','follow_up')"
        ),
        Index("ix_exam_reviews_attempt_time", "attempt_id", "created_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    attempt_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    event_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    classification: Mapped[str] = mapped_column(String(20))
    observation: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class CoverageLink(Base):
    __tablename__ = "curriculum_coverage_links"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        ForeignKeyConstraint(
            ["activity_id", "institution_id"],
            ["classroom_activities.id", "classroom_activities.institution_id"],
        ),
        ForeignKeyConstraint(
            ["plan_id", "institution_id"],
            ["lesson_plans.id", "lesson_plans.institution_id"],
        ),
        CheckConstraint("objective_index >= 0"),
        CheckConstraint("(activity_id IS NULL) <> (plan_id IS NULL)"),
        UniqueConstraint("version_id", "objective_index", "activity_id"),
        UniqueConstraint("version_id", "objective_index", "plan_id"),
        Index("ix_coverage_group_version", "group_id", "version_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_document_versions.id")
    )
    objective_index: Mapped[int] = mapped_column(Integer)
    activity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    plan_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    linked_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )


class RecommendationJob(Base):
    __tablename__ = "educational_recommendation_jobs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        UniqueConstraint("owner_id", "request_id"),
        CheckConstraint("status IN ('queued','running','ready','failed')"),
        CheckConstraint("review_status IN ('pending','accepted','dismissed')"),
        Index("ix_recommendation_claim", "status", "next_run"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_document_versions.id")
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("profiles.id"))
    request_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    request: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    review_status: Mapped[str] = mapped_column(String(20), default="pending")
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    usage: Mapped[dict] = mapped_column(JSON, default=dict)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_run: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    error_code: Mapped[str | None] = mapped_column(String(60))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("profiles.id")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
