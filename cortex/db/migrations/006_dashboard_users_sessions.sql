CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    initials TEXT NOT NULL
);

INSERT INTO users (id, name, role, initials)
VALUES
    ('aryan', 'Aryan Dhamdhere', 'Backend Developer', 'AD'),
    ('priya', 'Priya Sharma', 'Data Analyst', 'PS'),
    ('rohan', 'Rohan Mehta', 'UI/UX Designer', 'RM'),
    ('sneha', 'Sneha Kulkarni', 'Research Intern', 'SK')
ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS pipeline_sessions (
    id UUID PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    started_at TIMESTAMPTZ NOT NULL,
    stopped_at TIMESTAMPTZ,
    status TEXT NOT NULL,
    process_id INTEGER,
    episode_count INTEGER NOT NULL DEFAULT 0,
    is_seeded BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS discarded_activity (
    id BIGSERIAL PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    session_id UUID NOT NULL REFERENCES pipeline_sessions(id) ON DELETE CASCADE,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    reason TEXT NOT NULL CHECK (
        reason IN ('app', 'domain', 'private_mode', 'title_keyword', 'blocklist')
    ),
    is_seeded BOOLEAN NOT NULL DEFAULT FALSE
);

ALTER TABLE frames
    ADD COLUMN IF NOT EXISTS user_id TEXT REFERENCES users(id),
    ADD COLUMN IF NOT EXISTS session_id UUID REFERENCES pipeline_sessions(id),
    ADD COLUMN IF NOT EXISTS redactions_applied INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS is_seeded BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE episodes
    ADD COLUMN IF NOT EXISTS user_id TEXT REFERENCES users(id),
    ADD COLUMN IF NOT EXISTS session_id UUID REFERENCES pipeline_sessions(id),
    ADD COLUMN IF NOT EXISTS redactions_applied INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'stored',
    ADD COLUMN IF NOT EXISTS discard_reason TEXT,
    ADD COLUMN IF NOT EXISTS is_seeded BOOLEAN NOT NULL DEFAULT FALSE;

CREATE INDEX IF NOT EXISTS frames_user_session_time_idx
    ON frames (user_id, session_id, captured_at);

CREATE INDEX IF NOT EXISTS episodes_user_session_time_idx
    ON episodes (user_id, session_id, started_at);

CREATE INDEX IF NOT EXISTS discarded_activity_user_session_time_idx
    ON discarded_activity (user_id, session_id, occurred_at);
