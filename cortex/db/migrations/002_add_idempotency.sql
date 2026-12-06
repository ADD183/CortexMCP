ALTER TABLE frames ADD COLUMN IF NOT EXISTS idempotency_key TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS frames_idempotency_key_uidx
ON frames(idempotency_key)
WHERE idempotency_key IS NOT NULL;
