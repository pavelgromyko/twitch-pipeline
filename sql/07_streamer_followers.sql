CREATE TABLE IF NOT EXISTS twitch.streamer_followers
(
    tracking_date  Date,
    user_id        UInt64,
    followers      UInt32
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(tracking_date)
ORDER BY (user_id, tracking_date);