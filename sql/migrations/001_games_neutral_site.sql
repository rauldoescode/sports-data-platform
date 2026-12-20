-- Existing games must be classified from source data before enforcing NOT NULL.
ALTER TABLE games ADD COLUMN IF NOT EXISTS is_neutral_site BOOLEAN NOT NULL;
