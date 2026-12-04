"""Extend document jobs to inventory curricular scope over existing chunks."""

import sqlalchemy as sa

from alembic import op

revision = "04e8fd29c6b1"
down_revision = "f076cd2e4b9a"


def upgrade() -> None:
    op.add_column(
        "document_processing_jobs",
        sa.Column(
            "processing_mode", sa.String(20), nullable=False, server_default="ingest"
        ),
    )
    op.add_column(
        "document_processing_jobs", sa.Column("scope_requested_by", sa.Uuid())
    )
    op.create_foreign_key(
        "fk_document_scope_requester",
        "document_processing_jobs",
        "profiles",
        ["scope_requested_by"],
        ["id"],
    )
    op.create_check_constraint(
        "ck_document_job_mode",
        "document_processing_jobs",
        "processing_mode IN ('ingest','scope_review')",
    )


def downgrade() -> None:
    raise RuntimeError(
        "Downgrade could resume scope review as destructive re-ingestion"
    )
