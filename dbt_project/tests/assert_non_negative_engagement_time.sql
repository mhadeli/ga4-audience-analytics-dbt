-- Fails if any session or daily aggregate records negative engagement time
SELECT
    session_key,
    session_date,
    total_engagement_time_sec
FROM {{ ref('int_ga4__sessions') }}
WHERE total_engagement_time_sec < 0
    OR session_duration_sec < 0
