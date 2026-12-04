BEGIN;

-- Running upgrade 97815df9815c -> 080235effdd6

INSERT INTO role_permissions (role_id, permission) SELECT id, 'classroom:teach' FROM roles WHERE scope_type='institution' AND name='teacher' ON CONFLICT DO NOTHING;

CREATE TABLE question_versions (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    subject_id UUID NOT NULL, 
    family_id UUID NOT NULL, 
    version INTEGER NOT NULL, 
    author_id UUID NOT NULL, 
    content JSON NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (version > 0), 
    FOREIGN KEY(author_id) REFERENCES profiles (id), 
    FOREIGN KEY(institution_id) REFERENCES institutions (id), 
    FOREIGN KEY(subject_id, institution_id) REFERENCES subjects (id, institution_id), 
    UNIQUE (family_id, version), 
    UNIQUE (id, institution_id)
);

CREATE INDEX ix_question_versions_institution_id ON question_versions (institution_id);

CREATE INDEX ix_question_versions_subject_id ON question_versions (subject_id);

CREATE TABLE classroom_activities (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    group_id UUID NOT NULL, 
    author_id UUID NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    revision INTEGER NOT NULL, 
    content JSON NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (status IN ('draft','published','closed')), 
    FOREIGN KEY(author_id) REFERENCES profiles (id), 
    FOREIGN KEY(group_id, institution_id) REFERENCES class_groups (id, institution_id), 
    UNIQUE (id, institution_id)
);

CREATE INDEX ix_classroom_activities_group_id ON classroom_activities (group_id);

CREATE INDEX ix_classroom_activities_institution_id ON classroom_activities (institution_id);

CREATE TABLE classroom_participants (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    group_id UUID NOT NULL, 
    membership_id UUID NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    team_key VARCHAR(80), 
    PRIMARY KEY (id), 
    CHECK (status IN ('active','revoked')), 
    FOREIGN KEY(group_id, institution_id) REFERENCES class_groups (id, institution_id), 
    FOREIGN KEY(membership_id, institution_id) REFERENCES institution_memberships (id, institution_id), 
    UNIQUE (group_id, membership_id)
);

CREATE INDEX ix_classroom_participants_group_id ON classroom_participants (group_id);

CREATE INDEX ix_classroom_participants_institution_id ON classroom_participants (institution_id);

CREATE INDEX ix_classroom_participants_membership_id ON classroom_participants (membership_id);

CREATE TABLE activity_revisions (
    id UUID NOT NULL, 
    activity_id UUID NOT NULL, 
    revision INTEGER NOT NULL, 
    content JSON NOT NULL, 
    actor_id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(activity_id) REFERENCES classroom_activities (id), 
    FOREIGN KEY(actor_id) REFERENCES profiles (id), 
    UNIQUE (activity_id, revision)
);

CREATE INDEX ix_activity_revisions_activity_id ON activity_revisions (activity_id);

CREATE TABLE activity_submissions (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    activity_id UUID NOT NULL, 
    owner_id UUID NOT NULL, 
    content JSON NOT NULL, 
    submitted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(activity_id, institution_id) REFERENCES classroom_activities (id, institution_id), 
    FOREIGN KEY(owner_id) REFERENCES profiles (id), 
    UNIQUE (activity_id, owner_id)
);

CREATE INDEX ix_activity_submissions_activity_id ON activity_submissions (activity_id);

CREATE INDEX ix_activity_submissions_institution_id ON activity_submissions (institution_id);

CREATE TABLE assessment_attempts (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    activity_id UUID NOT NULL, 
    student_id UUID NOT NULL, 
    number INTEGER NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    submitted_at TIMESTAMP WITH TIME ZONE, 
    revision INTEGER NOT NULL, 
    answers JSON NOT NULL, 
    grades JSON NOT NULL, 
    PRIMARY KEY (id), 
    CHECK (status IN ('in_progress','submitted','graded','released')), 
    CHECK (number > 0), 
    FOREIGN KEY(activity_id, institution_id) REFERENCES classroom_activities (id, institution_id), 
    FOREIGN KEY(student_id) REFERENCES profiles (id), 
    UNIQUE (activity_id, student_id, number)
);

CREATE INDEX ix_assessment_attempts_activity_id ON assessment_attempts (activity_id);

CREATE INDEX ix_assessment_attempts_institution_id ON assessment_attempts (institution_id);

CREATE INDEX ix_assessment_attempts_student_id ON assessment_attempts (student_id);

CREATE TABLE classroom_attachments (
    id UUID NOT NULL, 
    institution_id UUID NOT NULL, 
    activity_id UUID NOT NULL, 
    uploader_id UUID NOT NULL, 
    name VARCHAR(200) NOT NULL, 
    object_key VARCHAR(300) NOT NULL, 
    mime VARCHAR(80) NOT NULL, 
    size INTEGER NOT NULL, 
    purpose VARCHAR(20) NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(activity_id, institution_id) REFERENCES classroom_activities (id, institution_id), 
    CHECK (size > 0 AND size <= 10485760), 
    FOREIGN KEY(uploader_id) REFERENCES profiles (id), 
    UNIQUE (object_key)
);

CREATE INDEX ix_classroom_attachments_institution_id ON classroom_attachments (institution_id);

CREATE INDEX ix_classroom_attachments_activity_id ON classroom_attachments (activity_id);

ALTER TABLE classroom_attachments ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON classroom_attachments FROM anon, authenticated;

ALTER TABLE question_versions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON question_versions FROM anon, authenticated;

ALTER TABLE classroom_activities ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON classroom_activities FROM anon, authenticated;

ALTER TABLE classroom_participants ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON classroom_participants FROM anon, authenticated;

ALTER TABLE activity_revisions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON activity_revisions FROM anon, authenticated;

ALTER TABLE activity_submissions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON activity_submissions FROM anon, authenticated;

ALTER TABLE assessment_attempts ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON assessment_attempts FROM anon, authenticated;

INSERT INTO roles (id, scope_type, name) VALUES (gen_random_uuid(), 'institution', 'student') ON CONFLICT (scope_type, name) DO NOTHING;

UPDATE alembic_version SET version_num='080235effdd6' WHERE alembic_version.version_num = '97815df9815c';

COMMIT;

