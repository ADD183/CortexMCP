BEGIN;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM exclusions
        WHERE kind = 'blocklist'
    ) THEN
        RAISE EXCEPTION
            'Export and remove blocklist rows before rolling back migration 005';
    END IF;
END
$$;

ALTER TABLE exclusions
    DROP CONSTRAINT IF EXISTS exclusions_kind_check;

ALTER TABLE exclusions
    ADD CONSTRAINT exclusions_kind_check
    CHECK (kind IN ('app', 'domain'));

COMMIT;
