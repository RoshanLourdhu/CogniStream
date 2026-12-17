CREATE TABLE IF NOT EXISTS cognistream.activity_events
(
    event_id UUID,
    developer_id String,
    developer_name String,
    timestamp DateTime64(3, 'UTC'),
    duration_sec UInt32,
    source LowCardinality(String),
    event_type LowCardinality(String),
    category LowCardinality(String),
    is_interruption Bool,
    context_tag String,
    metadata String
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(timestamp)
ORDER BY (developer_id, timestamp, event_id);
