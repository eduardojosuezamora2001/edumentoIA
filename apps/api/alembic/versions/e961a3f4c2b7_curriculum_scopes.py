"""Add published academic curriculum editions, mappings and assignments."""

import sqlalchemy as sa

from alembic import op

revision = "e961a3f4c2b7"
down_revision = "d844bc6b70a2"


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_chunk_version_scope", "document_chunks", ["id", "version_id"]
    )
    op.add_column("rag_conversations", sa.Column("group_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_rag_conversation_group",
        "rag_conversations",
        "class_groups",
        ["group_id", "institution_id"],
        ["id", "institution_id"],
    )
    op.execute("""
    CREATE TABLE academic_curricula (
        id UUID NOT NULL, 
        institution_id UUID NOT NULL, 
        code VARCHAR(40) NOT NULL, 
        title VARCHAR(200) NOT NULL, 
        kind VARCHAR(24) NOT NULL, 
        PRIMARY KEY (id), 
        UNIQUE (id, institution_id), 
        UNIQUE (institution_id, code), 
        CONSTRAINT ck_academic_curriculum_kind CHECK (kind IN ('curriculum','institutional_plan')), 
        FOREIGN KEY(institution_id) REFERENCES institutions (id)
    )
    """)
    op.execute("""
    CREATE TABLE academic_curriculum_editions (
        id UUID NOT NULL, 
        institution_id UUID NOT NULL, 
        curriculum_id UUID NOT NULL, 
        number INTEGER NOT NULL, 
        created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
        published_at TIMESTAMP WITH TIME ZONE, 
        published_by UUID, 
        PRIMARY KEY (id), 
        FOREIGN KEY(curriculum_id, institution_id) REFERENCES academic_curricula (id, institution_id), 
        UNIQUE (id, institution_id), 
        UNIQUE (curriculum_id, number), 
        CONSTRAINT ck_curriculum_edition_number CHECK (number > 0), 
        FOREIGN KEY(published_by) REFERENCES profiles (id)
    )
    """)
    op.execute("""
    CREATE TABLE academic_curriculum_sources (
        edition_id UUID NOT NULL, 
        version_id UUID NOT NULL, 
        institution_id UUID NOT NULL, 
        PRIMARY KEY (edition_id, version_id), 
        FOREIGN KEY(edition_id, institution_id) REFERENCES academic_curriculum_editions (id, institution_id), 
        UNIQUE (edition_id, version_id, institution_id), 
        FOREIGN KEY(version_id) REFERENCES curriculum_document_versions (id)
    )
    """)
    op.execute("""
    CREATE INDEX ix_academic_curriculum_source_version ON academic_curriculum_sources (version_id)
    """)
    op.execute("""
    CREATE TABLE academic_curriculum_scopes (
        id UUID NOT NULL, 
        institution_id UUID NOT NULL, 
        edition_id UUID NOT NULL, 
        version_id UUID NOT NULL, 
        chunk_id UUID NOT NULL, 
        program_id UUID NOT NULL, 
        subject_id UUID, 
        level_id UUID, 
        cycle_id UUID, 
        basis VARCHAR(16) NOT NULL, 
        evidence VARCHAR(1500) NOT NULL, 
        PRIMARY KEY (id), 
        FOREIGN KEY(edition_id, version_id, institution_id) REFERENCES academic_curriculum_sources (edition_id, version_id, institution_id), 
        FOREIGN KEY(chunk_id, version_id) REFERENCES document_chunks (id, version_id), 
        FOREIGN KEY(program_id, institution_id) REFERENCES education_programs (id, institution_id), 
        FOREIGN KEY(subject_id, institution_id) REFERENCES subjects (id, institution_id), 
        FOREIGN KEY(level_id, program_id, institution_id) REFERENCES program_levels (id, program_id, institution_id), 
        FOREIGN KEY(cycle_id, program_id, institution_id) REFERENCES education_cycles (id, program_id, institution_id), 
        CONSTRAINT ck_curriculum_scope_one_layer CHECK (level_id IS NULL OR cycle_id IS NULL), 
        CONSTRAINT ck_curriculum_scope_basis CHECK (basis IN ('explicit','adaptation'))
    )
    """)
    op.execute("""
    CREATE INDEX ix_curriculum_scope_chunk ON academic_curriculum_scopes (chunk_id)
    """)
    op.execute("""
    CREATE INDEX ix_curriculum_scope_context ON academic_curriculum_scopes (edition_id, program_id, subject_id, level_id, cycle_id)
    """)
    op.execute("""
    CREATE TABLE academic_curriculum_assignments (
        id UUID NOT NULL, 
        institution_id UUID NOT NULL, 
        edition_id UUID NOT NULL, 
        program_id UUID NOT NULL, 
        subject_id UUID, 
        level_id UUID, 
        offering_id UUID, 
        group_id UUID, 
        starts_on DATE NOT NULL, 
        ends_on DATE, 
        assigned_by UUID NOT NULL, 
        PRIMARY KEY (id), 
        FOREIGN KEY(edition_id, institution_id) REFERENCES academic_curriculum_editions (id, institution_id), 
        FOREIGN KEY(program_id, institution_id) REFERENCES education_programs (id, institution_id), 
        FOREIGN KEY(subject_id, institution_id) REFERENCES subjects (id, institution_id), 
        FOREIGN KEY(level_id, program_id, institution_id) REFERENCES program_levels (id, program_id, institution_id), 
        FOREIGN KEY(offering_id, institution_id) REFERENCES course_offerings (id, institution_id), 
        FOREIGN KEY(group_id, institution_id) REFERENCES class_groups (id, institution_id), 
        CONSTRAINT ck_curriculum_assignment_dates CHECK (ends_on IS NULL OR ends_on > starts_on), 
        FOREIGN KEY(assigned_by) REFERENCES profiles (id)
    )
    """)
    op.execute("""
    CREATE INDEX ix_curriculum_assignment_context ON academic_curriculum_assignments (institution_id, program_id, starts_on)
    """)
    op.execute("ALTER TABLE academic_curricula ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON academic_curricula FROM PUBLIC, anon, authenticated, service_role"
    )
    op.execute("ALTER TABLE academic_curriculum_editions ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON academic_curriculum_editions FROM PUBLIC, anon, authenticated, service_role"
    )
    op.execute("ALTER TABLE academic_curriculum_sources ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON academic_curriculum_sources FROM PUBLIC, anon, authenticated, service_role"
    )
    op.execute("ALTER TABLE academic_curriculum_scopes ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON academic_curriculum_scopes FROM PUBLIC, anon, authenticated, service_role"
    )
    op.execute("ALTER TABLE academic_curriculum_assignments ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON academic_curriculum_assignments FROM PUBLIC, anon, authenticated, service_role"
    )

    op.execute("""
    CREATE TABLE lesson_plan_applications (
        id UUID NOT NULL, 
        institution_id UUID NOT NULL, 
        plan_id UUID NOT NULL, 
        plan_revision INTEGER NOT NULL, 
        group_id UUID NOT NULL, 
        progress INTEGER NOT NULL, 
        notes VARCHAR(2000) NOT NULL, 
        revision INTEGER NOT NULL, 
        updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
        PRIMARY KEY (id), 
        FOREIGN KEY(plan_id, institution_id) REFERENCES lesson_plans (id, institution_id), 
        FOREIGN KEY(plan_id, plan_revision) REFERENCES lesson_plan_revisions (plan_id, revision), 
        FOREIGN KEY(group_id, institution_id) REFERENCES class_groups (id, institution_id), 
        UNIQUE (plan_id, plan_revision, group_id), 
        CONSTRAINT ck_plan_application_progress CHECK (progress BETWEEN 0 AND 100)
    )
    """)
    op.execute(
        "CREATE INDEX ix_plan_application_group ON lesson_plan_applications (group_id, institution_id)"
    )
    op.execute("ALTER TABLE lesson_plan_applications ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON lesson_plan_applications FROM PUBLIC, anon, authenticated, service_role"
    )


def downgrade() -> None:
    raise RuntimeError(
        "Downgrade would discard academic curricula and their assignments"
    )
