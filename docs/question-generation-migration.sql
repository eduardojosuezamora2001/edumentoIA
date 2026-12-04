BEGIN;

-- Running upgrade 080235effdd6 -> c34e2901ab67

CREATE TABLE question_generation_jobs (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    group_id UUID NOT NULL, 
    owner_id UUID NOT NULL, 
    request_id UUID NOT NULL, 
    request JSON NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    results JSON NOT NULL, 
    usage JSON NOT NULL, 
    attempts INTEGER NOT NULL, 
    next_run TIMESTAMP WITH TIME ZONE NOT NULL, 
    lease_until TIMESTAMP WITH TIME ZONE, 
    lease_token UUID, 
    error_code VARCHAR(60), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(group_id, institution_id) REFERENCES class_groups (id, institution_id), 
    UNIQUE (owner_id, request_id), 
    CHECK (status IN ('queued','running','ready','failed')), 
    FOREIGN KEY(owner_id) REFERENCES profiles (id)
);

CREATE INDEX ix_question_generation_jobs_institution_id ON question_generation_jobs (institution_id);

CREATE INDEX ix_question_generation_jobs_group_id ON question_generation_jobs (group_id);

CREATE INDEX ix_question_generation_jobs_owner_id ON question_generation_jobs (owner_id);

CREATE INDEX ix_question_generation_claim ON question_generation_jobs (status, next_run);

ALTER TABLE question_generation_jobs ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON question_generation_jobs FROM anon, authenticated;

UPDATE alembic_version SET version_num='c34e2901ab67' WHERE alembic_version.version_num = '080235effdd6';

COMMIT;

