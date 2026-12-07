ALTER TABLE frames
    ADD COLUMN IF NOT EXISTS extraction_method TEXT NOT NULL DEFAULT 'unknown',
    ADD COLUMN IF NOT EXISTS ocr_confidence REAL;
