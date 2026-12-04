BEGIN;

-- Running upgrade a28be06f1c92 -> 97815df9815c

CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;

CREATE TABLE rag_conversations (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    owner_id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(institution_id) REFERENCES institutions (id), 
    FOREIGN KEY(owner_id) REFERENCES profiles (id)
);

CREATE INDEX ix_rag_conversations_institution_id ON rag_conversations (institution_id);

CREATE INDEX ix_rag_conversations_owner_id ON rag_conversations (owner_id);

CREATE TABLE rag_daily_usage (
    institution_id UUID NOT NULL, 
    day DATE NOT NULL, 
    calls INTEGER NOT NULL, 
    reserved_tokens INTEGER NOT NULL, 
    PRIMARY KEY (institution_id, day), 
    FOREIGN KEY(institution_id) REFERENCES institutions (id)
);

CREATE TABLE rag_messages (
    id UUID NOT NULL, 
    conversation_id UUID NOT NULL, 
    prompt TEXT NOT NULL, 
    response JSON NOT NULL, 
    usage JSON NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(conversation_id) REFERENCES rag_conversations (id)
);

CREATE INDEX ix_rag_messages_conversation_id ON rag_messages (conversation_id);

CREATE TABLE curriculum_documents (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    owner_id UUID NOT NULL, 
    title VARCHAR(200) NOT NULL, 
    scope VARCHAR(20) NOT NULL, 
    provenance VARCHAR(2000) NOT NULL, 
    license VARCHAR(1000) NOT NULL, 
    program_id UUID, 
    level_id UUID, 
    subject_id UUID, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (scope IN ('personal','institutional','official')), 
    FOREIGN KEY(institution_id) REFERENCES institutions (id), 
    FOREIGN KEY(level_id, program_id, institution_id) REFERENCES program_levels (id, program_id, institution_id), 
    FOREIGN KEY(owner_id) REFERENCES profiles (id), 
    FOREIGN KEY(program_id, institution_id) REFERENCES education_programs (id, institution_id), 
    FOREIGN KEY(subject_id, institution_id) REFERENCES subjects (id, institution_id), 
    UNIQUE (id, institution_id)
);

CREATE INDEX ix_curriculum_documents_institution_id ON curriculum_documents (institution_id);

CREATE TABLE curriculum_document_versions (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    number INTEGER NOT NULL, 
    revision INTEGER NOT NULL, 
    checksum VARCHAR(64) NOT NULL, 
    object_key VARCHAR(300) NOT NULL, 
    size INTEGER NOT NULL, 
    status VARCHAR(30) NOT NULL, 
    proposal JSON NOT NULL, 
    pages INTEGER NOT NULL, 
    reviewed_by UUID, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (status IN ('uploaded','processing','awaiting_review','approved','published','rejected','failed')), 
    FOREIGN KEY(document_id, institution_id) REFERENCES curriculum_documents (id, institution_id), 
    FOREIGN KEY(reviewed_by) REFERENCES profiles (id), 
    UNIQUE (document_id, checksum), 
    UNIQUE (document_id, number), 
    UNIQUE (id, institution_id), 
    UNIQUE (object_key)
);

CREATE INDEX ix_curriculum_document_versions_document_id ON curriculum_document_versions (document_id);

CREATE INDEX ix_curriculum_document_versions_institution_id ON curriculum_document_versions (institution_id);

CREATE TABLE curriculum_adoptions (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    version_id UUID NOT NULL, 
    actor_id UUID NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(actor_id) REFERENCES profiles (id), 
    FOREIGN KEY(institution_id) REFERENCES institutions (id), 
    FOREIGN KEY(version_id) REFERENCES curriculum_document_versions (id), 
    UNIQUE (institution_id, version_id)
);

CREATE INDEX ix_curriculum_adoptions_institution_id ON curriculum_adoptions (institution_id);

CREATE INDEX ix_curriculum_adoptions_version_id ON curriculum_adoptions (version_id);

CREATE TABLE document_chunks (
    id UUID NOT NULL, 
    version_id UUID NOT NULL, 
    ordinal INTEGER NOT NULL, 
    page INTEGER NOT NULL, 
    section VARCHAR(300) NOT NULL, 
    text TEXT NOT NULL, 
    model VARCHAR(200) NOT NULL, 
    embedding VECTOR(1536) NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (page > 0), 
    FOREIGN KEY(version_id) REFERENCES curriculum_document_versions (id), 
    UNIQUE (version_id, ordinal)
);

CREATE INDEX ix_chunks_embedding ON document_chunks USING hnsw (embedding vector_cosine_ops);

CREATE INDEX ix_document_chunks_version_id ON document_chunks (version_id);

CREATE TABLE document_processing_jobs (
    id UUID NOT NULL, 
    version_id UUID NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    attempts INTEGER NOT NULL, 
    progress INTEGER NOT NULL, 
    next_run TIMESTAMP WITH TIME ZONE NOT NULL, 
    lease_until TIMESTAMP WITH TIME ZONE, 
    lease_token UUID, 
    error_code VARCHAR(80), 
    metrics JSON NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (status IN ('queued','running','done','failed')), 
    FOREIGN KEY(version_id) REFERENCES curriculum_document_versions (id), 
    UNIQUE (version_id)
);

CREATE INDEX ix_document_jobs_claim ON document_processing_jobs (status, next_run);

CREATE TABLE lesson_plans (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    group_id UUID NOT NULL, 
    owner_id UUID NOT NULL, 
    revision INTEGER NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(group_id, institution_id) REFERENCES class_groups (id, institution_id), 
    FOREIGN KEY(owner_id) REFERENCES profiles (id)
);

CREATE INDEX ix_lesson_plans_group_id ON lesson_plans (group_id);

CREATE INDEX ix_lesson_plans_institution_id ON lesson_plans (institution_id);

CREATE TABLE lesson_plan_revisions (
    id UUID NOT NULL, 
    plan_id UUID NOT NULL, 
    revision INTEGER NOT NULL, 
    content JSON NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(plan_id) REFERENCES lesson_plans (id), 
    UNIQUE (plan_id, revision)
);

CREATE INDEX ix_lesson_plan_revisions_plan_id ON lesson_plan_revisions (plan_id);

ALTER TABLE rag_conversations ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON rag_conversations FROM anon, authenticated;

ALTER TABLE rag_daily_usage ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON rag_daily_usage FROM anon, authenticated;

ALTER TABLE rag_messages ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON rag_messages FROM anon, authenticated;

ALTER TABLE curriculum_documents ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON curriculum_documents FROM anon, authenticated;

ALTER TABLE curriculum_document_versions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON curriculum_document_versions FROM anon, authenticated;

ALTER TABLE curriculum_adoptions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON curriculum_adoptions FROM anon, authenticated;

ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON document_chunks FROM anon, authenticated;

ALTER TABLE document_processing_jobs ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON document_processing_jobs FROM anon, authenticated;

ALTER TABLE lesson_plans ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON lesson_plans FROM anon, authenticated;

ALTER TABLE lesson_plan_revisions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON lesson_plan_revisions FROM anon, authenticated;

INSERT INTO role_permissions (role_id, permission) SELECT id, 'curriculum:read' FROM roles WHERE scope_type='institution' AND name='teacher' ON CONFLICT DO NOTHING;

INSERT INTO role_permissions (role_id, permission) SELECT id, 'curriculum:upload' FROM roles WHERE scope_type='institution' AND name='teacher' ON CONFLICT DO NOTHING;

INSERT INTO role_permissions (role_id, permission) SELECT id, 'curriculum:read' FROM roles WHERE scope_type='institution' AND name='director' ON CONFLICT DO NOTHING;

INSERT INTO role_permissions (role_id, permission) SELECT id, 'curriculum:upload' FROM roles WHERE scope_type='institution' AND name='director' ON CONFLICT DO NOTHING;

INSERT INTO role_permissions (role_id, permission) SELECT id, 'curriculum:read' FROM roles WHERE scope_type='institution' AND name='administrator' ON CONFLICT DO NOTHING;

INSERT INTO role_permissions (role_id, permission) SELECT id, 'curriculum:upload' FROM roles WHERE scope_type='institution' AND name='administrator' ON CONFLICT DO NOTHING;

INSERT INTO role_permissions (role_id, permission) SELECT id, 'curriculum:publish' FROM roles WHERE scope_type='institution' AND name IN ('director','administrator') ON CONFLICT DO NOTHING;

UPDATE alembic_version SET version_num='97815df9815c' WHERE alembic_version.version_num = 'a28be06f1c92';

COMMIT;

