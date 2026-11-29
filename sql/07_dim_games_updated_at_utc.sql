-- One-time migration: make the time zone of updated_at explicit.
-- The server already runs in UTC, so stored values do not change.
ALTER TABLE twitch.dim_games MODIFY COLUMN updated_at DateTime('UTC');