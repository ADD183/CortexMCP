ALTER TABLE episodes
    ADD COLUMN IF NOT EXISTS summary_text TEXT;

UPDATE episodes
SET summary_text = summary
WHERE summary_text IS NULL;

ALTER TABLE episodes
    ALTER COLUMN summary_text SET NOT NULL;

ALTER TABLE episodes
    ADD COLUMN IF NOT EXISTS site TEXT,
    ADD COLUMN IF NOT EXISTS page_labels TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS top_window_titles TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS duration_seconds INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS evidence_from BIGINT,
    ADD COLUMN IF NOT EXISTS evidence_to BIGINT,
    ADD COLUMN IF NOT EXISTS embedding_model TEXT,
    ADD COLUMN IF NOT EXISTS compile_key TEXT;

UPDATE episodes
SET evidence_from = frame_ids[1],
    evidence_to = frame_ids[array_length(frame_ids, 1)]
WHERE array_length(frame_ids, 1) > 0
  AND (evidence_from IS NULL OR evidence_to IS NULL);

CREATE UNIQUE INDEX IF NOT EXISTS episodes_compile_key_uidx
    ON episodes (compile_key);
