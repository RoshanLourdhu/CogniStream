-- 1. Total activity events
SELECT count() AS total_events
FROM cognistream.activity_events;


-- 2. Developer-wise activity duration
SELECT
    developer_id,
    developer_name,
    sum(duration_sec) AS total_seconds,
    round(total_seconds / 60, 2) AS total_minutes
FROM cognistream.activity_events
GROUP BY developer_id, developer_name
ORDER BY total_seconds DESC;


-- 3. Interruption analysis
SELECT
    developer_id,
    countIf(is_interruption) AS interruption_count,
    count() AS total_events,
    round(interruption_count * 100.0 / total_events, 2)
        AS interruption_percentage
FROM cognistream.activity_events
GROUP BY developer_id;


-- 4. Activity by source
SELECT
    source,
    count() AS event_count,
    sum(duration_sec) AS total_seconds
FROM cognistream.activity_events
GROUP BY source
ORDER BY total_seconds DESC;


-- 5. Activity by category
SELECT
    category,
    count() AS event_count,
    sum(duration_sec) AS total_seconds
FROM cognistream.activity_events
GROUP BY category
ORDER BY total_seconds DESC;