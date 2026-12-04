"""Phase 5 monitoring, curriculum links and recommendation jobs.

Revision ID: 6b8f4a2c9d10
Revises: 4d0a8ee09a21
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "6b8f4a2c9d10"
down_revision: str | Sequence[str] | None = "4d0a8ee09a21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_attempt_id_institution", "assessment_attempts", ["id", "institution_id"]
    )
    op.create_unique_constraint(
        "uq_plan_id_institution", "lesson_plans", ["id", "institution_id"]
    )
    op.create_table(
        "exam_monitoring_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("client_event_id", sa.Uuid()),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["attempt_id", "institution_id"],
            ["assessment_attempts.id", "assessment_attempts.institution_id"],
        ),
        sa.UniqueConstraint("id", "institution_id"),
        sa.UniqueConstraint("attempt_id", "client_event_id"),
        sa.CheckConstraint("source IN ('browser','server')"),
        sa.CheckConstraint(
            "kind IN ('heartbeat','online','offline','visible','hidden',"
            "'focus','blur','fullscreen_enter','fullscreen_exit',"
            "'technical_error','autosave_failed')"
        ),
    )
    op.create_index(
        "ix_exam_monitoring_events_institution_id",
        "exam_monitoring_events",
        ["institution_id"],
    )
    op.create_index(
        "ix_exam_monitoring_events_attempt_id", "exam_monitoring_events", ["attempt_id"]
    )
    op.create_index(
        "ix_exam_events_attempt_time",
        "exam_monitoring_events",
        ["attempt_id", "observed_at"],
    )
    op.create_index(
        "ix_exam_events_institution_time",
        "exam_monitoring_events",
        ["institution_id", "observed_at"],
    )
    op.create_table(
        "exam_incident_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid()),
        sa.Column(
            "reviewer_id", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("classification", sa.String(20), nullable=False),
        sa.Column("observation", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["attempt_id", "institution_id"],
            ["assessment_attempts.id", "assessment_attempts.institution_id"],
        ),
        sa.ForeignKeyConstraint(
            ["event_id", "institution_id"],
            ["exam_monitoring_events.id", "exam_monitoring_events.institution_id"],
        ),
        sa.CheckConstraint(
            "classification IN ('technical','explained','inconclusive','follow_up')"
        ),
    )
    op.create_index(
        "ix_exam_incident_reviews_institution_id",
        "exam_incident_reviews",
        ["institution_id"],
    )
    op.create_index(
        "ix_exam_incident_reviews_attempt_id", "exam_incident_reviews", ["attempt_id"]
    )
    op.create_index(
        "ix_exam_reviews_attempt_time",
        "exam_incident_reviews",
        ["attempt_id", "created_at"],
    )
    op.create_table(
        "curriculum_coverage_links",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column(
            "version_id",
            sa.Uuid(),
            sa.ForeignKey("curriculum_document_versions.id"),
            nullable=False,
        ),
        sa.Column("objective_index", sa.Integer(), nullable=False),
        sa.Column("activity_id", sa.Uuid()),
        sa.Column("plan_id", sa.Uuid()),
        sa.Column("linked_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        sa.ForeignKeyConstraint(
            ["activity_id", "institution_id"],
            ["classroom_activities.id", "classroom_activities.institution_id"],
        ),
        sa.ForeignKeyConstraint(
            ["plan_id", "institution_id"],
            ["lesson_plans.id", "lesson_plans.institution_id"],
        ),
        sa.CheckConstraint("objective_index >= 0"),
        sa.CheckConstraint("(activity_id IS NULL) <> (plan_id IS NULL)"),
        sa.UniqueConstraint("version_id", "objective_index", "activity_id"),
        sa.UniqueConstraint("version_id", "objective_index", "plan_id"),
    )
    op.create_index(
        "ix_curriculum_coverage_links_institution_id",
        "curriculum_coverage_links",
        ["institution_id"],
    )
    op.create_index(
        "ix_coverage_group_version",
        "curriculum_coverage_links",
        ["group_id", "version_id"],
    )
    op.create_table(
        "educational_recommendation_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column(
            "version_id",
            sa.Uuid(),
            sa.ForeignKey("curriculum_document_versions.id"),
            nullable=False,
        ),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("request", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("review_status", sa.String(20), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("usage", sa.JSON(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_run", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("lease_token", sa.Uuid()),
        sa.Column("error_code", sa.String(60)),
        sa.Column("reviewed_by", sa.Uuid(), sa.ForeignKey("profiles.id")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("review_note", sa.String(1000)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        sa.UniqueConstraint("owner_id", "request_id"),
        sa.CheckConstraint("status IN ('queued','running','ready','failed')"),
        sa.CheckConstraint("review_status IN ('pending','accepted','dismissed')"),
    )
    op.create_index(
        "ix_educational_recommendation_jobs_institution_id",
        "educational_recommendation_jobs",
        ["institution_id"],
    )
    op.create_index(
        "ix_educational_recommendation_jobs_group_id",
        "educational_recommendation_jobs",
        ["group_id"],
    )
    op.create_index(
        "ix_recommendation_claim",
        "educational_recommendation_jobs",
        ["status", "next_run"],
    )
    for table in (
        "exam_monitoring_events",
        "exam_incident_reviews",
        "curriculum_coverage_links",
        "educational_recommendation_jobs",
    ):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {table} FROM anon, authenticated")


def downgrade() -> None:
    raise RuntimeError(
        "Phase 5 monitoring and review history requires an explicit retention decision"
    )
