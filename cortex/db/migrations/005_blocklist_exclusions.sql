BEGIN;

ALTER TABLE exclusions
    DROP CONSTRAINT IF EXISTS exclusions_kind_check;

ALTER TABLE exclusions
    ADD CONSTRAINT exclusions_kind_check
    CHECK (kind IN ('app', 'domain', 'blocklist'));

COMMIT;
