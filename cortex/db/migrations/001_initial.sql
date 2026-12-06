CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS frames (
    id BIGSERIAL PRIMARY KEY,
    idempotency_key TEXT UNIQUE,
    captured_at TIMESTAMPTZ NOT NULL,
    app_name TEXT NOT NULL,
    window_title TEXT NOT NULL,
    url TEXT,
    device_name TEXT NOT NULL DEFAULT '',
    redacted_text TEXT NOT NULL DEFAULT '',
    key_count INTEGER NOT NULL DEFAULT 0,
    click_count INTEGER NOT NULL DEFAULT 0,
    scroll_count INTEGER NOT NULL DEFAULT 0,
    perceptual_hash TEXT,
    inferred JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding VECTOR(384)
);

CREATE TABLE IF NOT EXISTS episodes (
    id BIGSERIAL PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ NOT NULL,
    app_name TEXT NOT NULL,
    window_title TEXT NOT NULL,
    summary TEXT NOT NULL,
    frame_ids BIGINT[] NOT NULL,
    inferred JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding VECTOR(384)
);

CREATE TABLE IF NOT EXISTS input_events (
    id BIGSERIAL PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL,
    key_count INTEGER NOT NULL DEFAULT 0,
    click_count INTEGER NOT NULL DEFAULT 0,
    scroll_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS exclusions (
    id BIGSERIAL PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('app', 'domain')),
    pattern TEXT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE(kind, pattern)
);

CREATE TABLE IF NOT EXISTS redaction_log (
    id BIGSERIAL PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    rule_name TEXT NOT NULL,
    match_count INTEGER NOT NULL DEFAULT 0,
    CHECK (match_count >= 0)
);
