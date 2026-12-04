-- Fails if engaged_sessions or conversions ever exceed total sessions
SELECT
    event_date,
    channel_group,
    device_category,
    sessions,
    engaged_sessions,
    conversions
FROM {{ ref('fct_daily_channel_performance') }}
WHERE engaged_sessions > sessions
    OR conversions > sessions
    OR sessions < 0
